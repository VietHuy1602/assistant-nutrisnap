"""
src/backend/routers/meal_plan_router.py
API Thực đơn gợi ý: tạo thực đơn, đổi món không thích, lưu thực đơn đã đồng ý.
"""

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from src.backend.models.database import get_session
from src.backend.models.schema import MealPlan
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user, verify_csrf_protection
from src.backend.services.meal_plan_service import REPLACE_REASONS, generate_plan, regenerate_days, replace_item
from src.backend.services.note_insights import note_feedback
from src.backend.services.plan_reminder_service import (
    ShoppingListOut,
    TomorrowOut,
    accept_tomorrow,
    drop_covered_suggestions,
    get_shopping_list,
    get_tomorrow,
)
from src.backend.services.recipe_service import RecipeUnavailable, ask_step, get_recipe

router = APIRouter(prefix="/api/v1/meal-plan", tags=["Meal Plan"])
VN_TZ = timezone(timedelta(hours=7))


def _today() -> date:
    return datetime.now(VN_TZ).date()


class GenerateRequest(BaseModel):
    days: int = Field(default=1, ge=1, le=7)
    start_date: date | None = None


class ReplaceRequest(BaseModel):
    plan: dict[str, Any]
    day_index: int = Field(..., ge=0, le=6)
    meal_type: str = Field(..., pattern="^(breakfast|lunch|dinner|snack)$")
    food_id: int
    reason: str = Field(default="taste", max_length=40)
    note: str | None = Field(default=None, max_length=200)


class CookTurn(BaseModel):
    q: str = Field(..., max_length=300)
    a: str = Field(..., max_length=1500)


class CookAskRequest(BaseModel):
    step_index: int = Field(..., ge=0, le=20)
    question: str = Field(..., min_length=1, max_length=300)
    history: list[CookTurn] = Field(default_factory=list, max_length=6)


class RegenerateDaysRequest(BaseModel):
    plan: dict[str, Any]
    day_indexes: list[int] = Field(..., min_length=1, max_length=7)


class AcceptRequest(BaseModel):
    plan: dict[str, Any]


def _check_plan(plan: dict[str, Any]) -> None:
    days = plan.get("plan")
    if not isinstance(days, list) or not 1 <= len(days) <= 7:
        raise HTTPException(status_code=422, detail="Thực đơn không hợp lệ.")


@router.post("/generate", summary="Tạo thực đơn gợi ý (chưa lưu)",
             dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("meal_plan", max_requests=20, window_seconds=60))])
def generate(req: GenerateRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return generate_plan(session, user.id, req.start_date or _today(), req.days)


@router.post("/replace", summary="Đổi một món người dùng không thích",
             dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("meal_plan", max_requests=40, window_seconds=60))])
def replace(req: ReplaceRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    _check_plan(req.plan)
    try:
        return replace_item(session, user.id, req.plan, req.day_index, req.meal_type, req.food_id, reason=req.reason, note=req.note)
    except (StopIteration, IndexError, KeyError) as exc:
        raise HTTPException(status_code=422, detail="Không tìm thấy món cần đổi.") from exc


@router.post("/regenerate-days", summary="Tạo lại một hoặc vài ngày, giữ nguyên các ngày khác",
             dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("meal_plan", max_requests=20, window_seconds=60))])
def regenerate(req: RegenerateDaysRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    _check_plan(req.plan)
    try:
        return regenerate_days(session, user.id, req.plan, req.day_indexes)
    except (IndexError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Ngày cần đổi không hợp lệ.") from exc


@router.post("/accept", summary="Lưu thực đơn người dùng đã đồng ý", status_code=201,
             dependencies=[Depends(verify_csrf_protection)])
def accept(req: AcceptRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    _check_plan(req.plan)
    row = MealPlan(user_id=user.id, start_date=str(req.plan.get("start_date", _today().isoformat())),
                   days=len(req.plan["plan"]), plan_json=json.dumps(req.plan, ensure_ascii=False))
    session.add(row)
    session.commit()
    session.refresh(row)
    drop_covered_suggestions(session, user.id)
    return {"id": row.id, "status": "accepted", "plan": req.plan}


@router.get("/current", summary="Thực đơn đã đồng ý: gộp các ngày từ hôm nay trở đi (tối đa 7 ngày)")
def current(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    rows = session.exec(
        select(MealPlan).where(MealPlan.user_id == user.id, MealPlan.status == "accepted").order_by(col(MealPlan.id))
    ).all()
    if not rows:
        return {"plan": None}
    # Thực đơn đồng ý sau ghi đè ngày trùng của thực đơn trước (vd: tuần + "ngày mai" đồng ý lúc 20h)
    by_date: dict[str, dict[str, Any]] = {}
    for row in rows:
        try:
            plan = json.loads(row.plan_json)
        except (TypeError, ValueError):
            continue
        for d in plan.get("plan") or []:
            if isinstance(d, dict) and isinstance(d.get("date"), str):
                by_date[d["date"]] = d
    upcoming = sorted(k for k in by_date if k >= _today().isoformat())[:7]
    if not upcoming:
        latest = json.loads(rows[-1].plan_json)
        return {"id": rows[-1].id, "status": "accepted", "plan": latest}
    base = json.loads(rows[-1].plan_json)
    merged = {**base, "start_date": upcoming[0], "days": len(upcoming), "plan": [by_date[k] for k in upcoming]}
    return {"id": rows[-1].id, "status": "accepted", "plan": merged}


@router.get("/tomorrow", response_model=TomorrowOut, summary="Gợi ý thực đơn ngày mai (nếu chưa có thực đơn đồng ý)")
def tomorrow(regenerate: bool = False, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_tomorrow(session, user.id, regenerate=regenerate)


@router.post("/tomorrow/accept", response_model=TomorrowOut, summary="Đồng ý thực đơn gợi ý cho ngày mai",
             dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("meal_plan_tomorrow", max_requests=20, window_seconds=60))])
def tomorrow_accept(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return accept_tomorrow(session, user.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/shopping-list", response_model=ShoppingListOut, summary="Nguyên liệu cần mua cho các món chưa tick trong ngày",
            dependencies=[Depends(rate_limit_dependency("shopping_list", max_requests=30, window_seconds=60))])
def shopping_list(day: date | None = Query(default=None, alias="date"), generate: bool = False,
                  user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_shopping_list(session, user.id, day, generate_missing=generate)


@router.get("/insights", summary="Điều chỉnh thực đơn rút ra từ ghi chú khi chụp món (30 ngày)")
def insights(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return {"insights": [i.model_dump() for i in note_feedback(session, user.id)["insights"]]}


@router.get("/reasons", summary="Danh sách lý do đổi món")
def reasons(user: AuthenticatedUser = Depends(get_current_user)):
    return [{"key": k, "label": v} for k, v in REPLACE_REASONS.items()]


@router.get("/recipe/{food_id}", summary="Nguyên liệu và cách nấu (1 khẩu phần)",
            dependencies=[Depends(rate_limit_dependency("recipe", max_requests=30, window_seconds=60))])
def recipe(food_id: int, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return get_recipe(session, food_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RecipeUnavailable as exc:
        raise HTTPException(status_code=503, detail="Chưa tạo được công thức lúc này, vui lòng thử lại sau.") from exc


@router.post("/recipe/{food_id}/ask", summary="Hỏi AI về bước đang nấu",
             dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("recipe_ask", max_requests=20, window_seconds=60))])
def ask_recipe_step(food_id: int, req: CookAskRequest, user: AuthenticatedUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    try:
        return ask_step(session, food_id, req.step_index, req.question, [t.model_dump() for t in req.history])
    except IndexError as exc:  # IndexError là lớp con của LookupError nên phải bắt trước
        raise HTTPException(status_code=400, detail="Bước nấu không hợp lệ.") from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RecipeUnavailable as exc:
        raise HTTPException(status_code=503, detail="AI chưa trả lời được lúc này, bạn thử hỏi lại sau nhé.") from exc
