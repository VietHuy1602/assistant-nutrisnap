"""
src/backend/services/plan_reminder_service.py
Thực đơn ngày mai (gợi ý lúc 20h) và danh sách đi chợ (nhắc lúc 6h).

- Gợi ý ngày mai: chỉ khi người dùng CHƯA có thực đơn đã đồng ý cho ngày mai. Gợi ý được lưu lại
  (MealPlan.status = "suggested") để thông báo, thẻ trên app và nút "Đồng ý" luôn nói về cùng một thực đơn.
- Danh sách đi chợ: nguyên liệu của các món trong thực đơn hôm đó mà người dùng CHƯA tick (chưa ăn/chụp).
  Nguyên liệu lấy từ công thức đã lưu (FoodRecipe); món chưa có công thức có thể tạo bằng AI khi người dùng yêu cầu.
"""

from __future__ import annotations

import json
import unicodedata
import zlib
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from src.backend.models.schema import FoodRecipe, FoodReference, MealPlan, get_vn_today, utc_now
from src.backend.services.diary_service import MEAL_LABEL, MEAL_ORDER, _plan_days, _planned_items, get_day
from src.backend.services.meal_plan_service import generate_plan

SUGGESTED = "suggested"
ACCEPTED = "accepted"
MAX_AI_RECIPES_PER_CALL = 6


# ---------------------------------------------------------------------------
# Thực đơn ngày mai
# ---------------------------------------------------------------------------


class TomorrowOut(BaseModel):
    date: date
    covered: bool  # đã có thực đơn đồng ý cho ngày mai
    suggestion_id: int | None
    plan: dict[str, Any] | None  # thực đơn 1 ngày (định dạng giống /meal-plan/generate)
    covered_dates: list[date]  # các ngày từ hôm nay trở đi đã có thực đơn đồng ý


def _covered_from_today(session: Session, user_id: int, today: date) -> list[date]:
    return sorted(d for d in (date.fromisoformat(k) for k in _plan_days(session, user_id)) if d >= today)


def _latest_suggestion(session: Session, user_id: int, day: date) -> MealPlan | None:
    return session.exec(
        select(MealPlan)
        .where(MealPlan.user_id == user_id, MealPlan.status == SUGGESTED, MealPlan.start_date == day.isoformat())
        .order_by(col(MealPlan.id).desc())
    ).first()


def get_tomorrow(session: Session, user_id: int, regenerate: bool = False) -> TomorrowOut:
    today = get_vn_today()
    tomorrow = today + timedelta(days=1)
    covered_dates = _covered_from_today(session, user_id, today)
    if tomorrow in covered_dates:
        return TomorrowOut(date=tomorrow, covered=True, suggestion_id=None, plan=None, covered_dates=covered_dates)

    row = None if regenerate else _latest_suggestion(session, user_id, tomorrow)
    if row is None:
        # Seed theo người dùng + ngày: cùng một ngày luôn ra cùng gợi ý (trừ khi người dùng bấm "Gợi ý khác")
        seed = zlib.crc32(f"{user_id}:{tomorrow.isoformat()}".encode())
        if regenerate:
            seed ^= zlib.crc32(utc_now().isoformat().encode())
        plan = generate_plan(session, user_id, tomorrow, 1, seed=seed)
        row = MealPlan(user_id=user_id, start_date=tomorrow.isoformat(), days=1,
                       plan_json=json.dumps(plan, ensure_ascii=False), status=SUGGESTED)
        session.add(row)
        session.commit()
        session.refresh(row)
    return TomorrowOut(date=tomorrow, covered=False, suggestion_id=row.id, plan=json.loads(row.plan_json),
                       covered_dates=covered_dates)


def accept_tomorrow(session: Session, user_id: int) -> TomorrowOut:
    """Đồng ý thực đơn gợi ý cho ngày mai (từ thẻ trên app hoặc nút trên thông báo)."""
    current = get_tomorrow(session, user_id)
    if current.covered:
        return current
    row = session.get(MealPlan, current.suggestion_id)
    if row is None or row.user_id != user_id:
        raise LookupError("Không tìm thấy thực đơn gợi ý.")
    row.status = ACCEPTED
    row.created_at = utc_now()
    session.add(row)
    session.commit()
    return get_tomorrow(session, user_id)


def drop_covered_suggestions(session: Session, user_id: int) -> None:
    """Sau khi người dùng đồng ý một thực đơn: bỏ các gợi ý cho những ngày đã có thực đơn."""
    covered = set(_plan_days(session, user_id))
    for row in session.exec(select(MealPlan).where(MealPlan.user_id == user_id, MealPlan.status == SUGGESTED)).all():
        if row.start_date in covered:
            session.delete(row)
    session.commit()


# ---------------------------------------------------------------------------
# Danh sách đi chợ
# ---------------------------------------------------------------------------


class ShoppingDish(BaseModel):
    food_id: int
    food_name: str
    meal_type: str
    meal_label: str
    has_recipe: bool


class ShoppingIngredient(BaseModel):
    key: str  # tên chuẩn hóa, dùng để lưu trạng thái "đã mua" trên máy
    name: str
    amounts: list[str]  # "200 g (Thịt kho tộ)"
    dishes: list[str]


class ShoppingListOut(BaseModel):
    date: date
    has_plan: bool
    dishes: list[ShoppingDish]  # các món chưa tick trong thực đơn
    ingredients: list[ShoppingIngredient]
    missing_recipes: int  # số món chưa có công thức (chưa biết nguyên liệu)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Mn").split())


def _recipes(session: Session, food_ids: list[int]) -> dict[int, dict[str, Any]]:
    if not food_ids:
        return {}
    rows = session.exec(select(FoodRecipe).where(col(FoodRecipe.food_id).in_(food_ids))).all()
    out: dict[int, dict[str, Any]] = {}
    for r in rows:
        try:
            out[r.food_id] = json.loads(r.recipe_json)
        except (TypeError, ValueError):
            continue
    return out


def get_shopping_list(session: Session, user_id: int, day: date | None = None, generate_missing: bool = False) -> ShoppingListOut:
    day = day or get_vn_today()
    checklist = get_day(session, user_id, day)
    _, plan_day = _plan_days(session, user_id).get(day.isoformat(), (None, None))
    planned = _planned_items(plan_day)

    todo: list[tuple[str, dict[str, Any]]] = []
    for mt in MEAL_ORDER:
        ticked = {i.food_id for m in checklist.meals if m.meal_type == mt for i in m.items if i.entry}
        todo += [(mt, it) for it in planned[mt] if it["food_id"] not in ticked]

    ids = sorted({it["food_id"] for _, it in todo})
    recipes = _recipes(session, ids)
    if generate_missing:
        from src.backend.services.recipe_service import RecipeUnavailable, get_recipe

        for fid in [i for i in ids if i not in recipes][:MAX_AI_RECIPES_PER_CALL]:
            if session.get(FoodReference, fid) is None:
                continue
            try:
                recipes[fid] = get_recipe(session, fid)
            except (RecipeUnavailable, LookupError):
                break  # AI đang lỗi: không thử tiếp các món còn lại

    merged: dict[str, ShoppingIngredient] = {}
    dishes: list[ShoppingDish] = []
    for mt, it in todo:
        recipe = recipes.get(it["food_id"])
        dishes.append(ShoppingDish(food_id=it["food_id"], food_name=it["food_name"], meal_type=mt,
                                   meal_label=MEAL_LABEL[mt], has_recipe=recipe is not None))
        for ing in (recipe or {}).get("ingredients") or []:
            name = str(ing.get("name") or "").strip()
            if not name:
                continue
            key = _norm(name)
            entry = merged.setdefault(key, ShoppingIngredient(key=key, name=name, amounts=[], dishes=[]))
            amount = str(ing.get("amount") or "").strip()
            entry.amounts.append(f"{amount} ({it['food_name']})" if amount else it["food_name"])
            if it["food_name"] not in entry.dishes:
                entry.dishes.append(it["food_name"])

    return ShoppingListOut(
        date=day,
        has_plan=plan_day is not None,
        dishes=dishes,
        ingredients=sorted(merged.values(), key=lambda i: i.key),
        missing_recipes=sum(1 for d in dishes if not d.has_recipe),
    )
