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
from src.backend.services.buddy_service import (
    BuddiesOut,
    ChatOut,
    UnreadOut,
    get_chat,
    send_message,
    unread_counts,
    join_by_code,
    list_buddies,
    mark_cheers_read,
    remove_link,
    reset_code,
    send_cheer,
)
from src.backend.services.group_challenge_service import GroupChallengeOut, create_group, leave_group, list_groups

router = APIRouter(prefix="/api/v1/buddies", tags=["Buddies"])


class JoinRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=12)


class CheerRequest(BaseModel):
    kind: str = Field(..., max_length=30)


class MessageRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=500)


class GroupRequest(BaseModel):
    kind: str = Field(..., max_length=30)
    link_ids: list[int] = Field(..., min_length=1, max_length=4)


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


@router.post(
    "/cheers/read",
    response_model=BuddiesOut,
    summary="Đánh dấu đã xem các lời cổ vũ",
    dependencies=[Depends(verify_csrf_protection)],
)
def cheers_read_endpoint(current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return mark_cheers_read(session, current_user.id)


@router.get("/unread", response_model=UnreadOut, summary="Số lời cổ vũ và tin nhắn chưa đọc")
def unread_endpoint(current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return unread_counts(session, current_user.id)


@router.get("/{link_id}/messages", response_model=ChatOut, summary="Tin nhắn với một bạn đồng hành (đánh dấu đã đọc)")
def messages_endpoint(link_id: int, after_id: int | None = None, current_user: AuthenticatedUser = Depends(get_current_user),
                      session: Session = Depends(get_session)):
    try:
        return get_chat(session, current_user.id, link_id, after_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{link_id}/messages",
    response_model=ChatOut,
    status_code=status.HTTP_201_CREATED,
    summary="Gửi tin nhắn cho bạn đồng hành",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("buddy_message", max_requests=30, window_seconds=60))],
)
def send_message_endpoint(link_id: int, req: MessageRequest, current_user: AuthenticatedUser = Depends(get_current_user),
                          session: Session = Depends(get_session)):
    try:
        return send_message(session, current_user.id, link_id, req.body)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/groups", response_model=list[GroupChallengeOut], summary="Thử thách nhóm đang tham gia")
def groups_endpoint(current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return list_groups(session, current_user.id)


@router.post(
    "/groups",
    response_model=list[GroupChallengeOut],
    status_code=status.HTTP_201_CREATED,
    summary="Tạo thử thách nhóm 7 ngày với bạn đồng hành",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("group_create", max_requests=10, window_seconds=60))],
)
def create_group_endpoint(req: GroupRequest, current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return create_group(session, current_user.id, req.kind, req.link_ids)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/groups/{challenge_id}/leave",
    response_model=list[GroupChallengeOut],
    summary="Rời thử thách nhóm",
    dependencies=[Depends(verify_csrf_protection)],
)
def leave_group_endpoint(challenge_id: int, current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return leave_group(session, current_user.id, challenge_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/{link_id}/cheer",
    response_model=BuddiesOut,
    summary="Gửi lời cổ vũ có sẵn cho bạn đồng hành (1 lần / ngày)",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("buddy_cheer", max_requests=20, window_seconds=60))],
)
def cheer_endpoint(link_id: int, req: CheerRequest, current_user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return send_cheer(session, current_user.id, link_id, req.kind)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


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
