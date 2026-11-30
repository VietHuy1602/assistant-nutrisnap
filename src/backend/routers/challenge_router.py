"""
src/backend/routers/challenge_router.py
Thử thách ngắn hạn & huy hiệu (tính từ checklist ảnh món theo thực đơn).
"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from src.backend.models.database import get_session
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user
from src.backend.services.challenge_service import ChallengesOut, get_challenges

router = APIRouter(prefix="/api/v1/challenges", tags=["Challenges & Badges"])


@router.get("", response_model=ChallengesOut, summary="Tiến độ thử thách và huy hiệu đã đạt")
def challenges_endpoint(
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return get_challenges(session, current_user.id)
