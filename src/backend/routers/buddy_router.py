"""
src/backend/routers/buddy_router.py
Bạn đồng hành: mã mời, kết nối, xem số món đã tick của nhau (không lộ ảnh/ghi chú/calo/cân nặng).
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlmodel import Session

from src.backend.core.config import settings
from src.backend.models.database import get_session
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user, verify_csrf_protection
from src.backend.services.buddy_service import BuddiesOut, join_by_code, list_buddies, remove_link, reset_code

router = APIRouter(prefix="/api/v1/buddies", tags=["Buddies"])


class JoinRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=12)


@router.get("", response_model=BuddiesOut, summary="Mã mời của tôi và tiến độ hôm nay của bạn đồng hành")
def buddies_endpoint(current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return list_buddies(session, current_user.id)


@router.post(
    "/join",
    response_model=BuddiesOut,
    summary="Kết nối bạn đồng hành bằng mã mời",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("buddy_join", max_requests=10, window_seconds=60))],
)
def join_endpoint(req: JoinRequest, current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return join_by_code(session, current_user.id, req.code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/code/reset",
    summary="Đổi mã mời (mã cũ hết hiệu lực)",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("buddy_code", settings.DATA_MUTATION_RATE_LIMIT))],
)
def reset_code_endpoint(current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return {"my_code": reset_code(session, current_user.id)}


@router.delete(
    "/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hủy kết nối bạn đồng hành",
    dependencies=[Depends(verify_csrf_protection)],
)
def remove_endpoint(link_id: int, current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    if not remove_link(session, current_user.id, link_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy kết nối.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
