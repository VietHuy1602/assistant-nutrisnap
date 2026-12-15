"""
src/backend/routers/roadmap_router.py
Lộ trình tới mục tiêu: dự báo ngày đạt mục tiêu, calo thích ứng theo cơ thể thật, ngân sách calo tuần.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from src.backend.core.config import settings
from src.backend.models.database import get_session
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user, verify_csrf_protection
from src.backend.services.roadmap_service import Roadmap, apply_adjustment, build_roadmap

router = APIRouter(prefix="/api/v1/roadmap", tags=["Roadmap"])


@router.get("", response_model=Roadmap, summary="Lộ trình tới mục tiêu, đề xuất calo thích ứng và ngân sách calo tuần")
def roadmap(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return build_roadmap(session, user.id)


@router.post(
    "/apply-adjustment",
    response_model=Roadmap,
    summary="Đồng ý điều chỉnh hạn mức calo theo đề xuất (server tính lại, tối đa 200 kcal mỗi lần)",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("roadmap_adjust", settings.DATA_MUTATION_RATE_LIMIT))],
)
def adjust(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return apply_adjustment(session, user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
