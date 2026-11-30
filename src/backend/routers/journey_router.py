"""
src/backend/routers/journey_router.py
Hành trình của tôi: "Ngày này…" và các cột mốc.
"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from src.backend.models.database import get_session
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user
from src.backend.services.journey_service import JourneyOut, get_journey

router = APIRouter(prefix="/api/v1/journey", tags=["Journey"])


@router.get("", response_model=JourneyOut, summary="Ảnh 'Ngày này…' và các cột mốc của người dùng")
def journey(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_journey(session, user.id)
