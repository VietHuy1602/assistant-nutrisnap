"""
src/backend/routers/coach_router.py
Coach tổng kết tuần và mục tiêu nhỏ mỗi tuần.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session

from src.backend.core.config import settings
from src.backend.models.database import get_session
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user, verify_csrf_protection
from src.backend.services.coach_service import WeeklyCheckinOut, clear_weekly_goal, set_weekly_goal, weekly_checkin

router = APIRouter(prefix="/api/v1/coach", tags=["Weekly Coach"])


class GoalRequest(BaseModel):
    goal_key: str = Field(..., max_length=40)


@router.get("/weekly", response_model=WeeklyCheckinOut, summary="Coach tổng kết 7 ngày qua và mục tiêu tuần")
def weekly(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return weekly_checkin(session, user.id)


@router.post("/weekly-goal", response_model=WeeklyCheckinOut, summary="Chọn mục tiêu nhỏ cho tuần",
             dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("coach_goal", settings.DATA_MUTATION_RATE_LIMIT))])
def choose_goal(req: GoalRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return set_weekly_goal(session, user.id, req.goal_key)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.delete("/weekly-goal", response_model=WeeklyCheckinOut, summary="Bỏ mục tiêu tuần để chọn lại",
               dependencies=[Depends(verify_csrf_protection)])
def remove_goal(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return clear_weekly_goal(session, user.id)
