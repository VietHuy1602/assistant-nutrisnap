"""
src/backend/routers/rewards_router.py
Phần thưởng: Lá, nhiệm vụ mỗi ngày, vườn, cấp độ, cửa hàng, tặng Lá, bảng xếp hạng nhóm, đổi quà minh họa.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import Session

from src.backend.core.config import settings
from src.backend.models.database import get_session
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user, verify_csrf_protection
from src.backend.services.rewards_service import (
    LeaderRow,
    PrizesOut,
    RewardsSummary,
    ShopOut,
    buy_item,
    claim_rewards,
    equip_item,
    get_prizes,
    get_shop,
    get_summary,
    gift_leaves,
    group_leaderboard,
    redeem_prize,
    set_leaderboard_opt_in,
)

router = APIRouter(prefix="/api/v1/rewards", tags=["Rewards"])
_mutation = [Depends(verify_csrf_protection), Depends(rate_limit_dependency("rewards", settings.DATA_MUTATION_RATE_LIMIT))]


class ItemRequest(BaseModel):
    item_key: str = Field(..., max_length=40)


class EquipRequest(BaseModel):
    category: str = Field(..., max_length=20)
    item_key: str | None = Field(default=None, max_length=40)


class SettingsRequest(BaseModel):
    leaderboard_opt_in: bool


class GiftRequest(BaseModel):
    link_id: int
    amount: int


class PrizeRequest(BaseModel):
    prize_key: str = Field(..., max_length=40)


def _bad(exc: Exception) -> HTTPException:
    code = status.HTTP_404_NOT_FOUND if isinstance(exc, LookupError) else status.HTTP_400_BAD_REQUEST
    return HTTPException(status_code=code, detail=str(exc))


@router.get("/summary", response_model=RewardsSummary, summary="Lá, cấp độ, nhiệm vụ hôm nay, vườn, vật phẩm")
def summary(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_summary(session, user.id)


@router.post("/claim", response_model=RewardsSummary, summary="Nhận Lá cho nhiệm vụ / huy hiệu / thử thách nhóm đã xong", dependencies=_mutation)
def claim(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    earned = claim_rewards(session, user.id)
    return get_summary(session, user.id, earned)


@router.get("/shop", response_model=ShopOut, summary="Cửa hàng đổi Lá")
def shop(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_shop(session, user.id)


@router.post("/shop/buy", response_model=ShopOut, summary="Mua vật phẩm bằng Lá", dependencies=_mutation)
def buy(req: ItemRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return buy_item(session, user.id, req.item_key)
    except (ValueError, LookupError) as exc:
        raise _bad(exc) from exc


@router.post("/equip", response_model=RewardsSummary, summary="Dùng / bỏ dùng vật phẩm", dependencies=_mutation)
def equip(req: EquipRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return equip_item(session, user.id, req.item_key, req.category)
    except (ValueError, LookupError) as exc:
        raise _bad(exc) from exc


@router.post("/settings", response_model=RewardsSummary, summary="Bật/tắt tham gia bảng xếp hạng nhóm", dependencies=_mutation)
def update_settings(req: SettingsRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return set_leaderboard_opt_in(session, user.id, req.leaderboard_opt_in)


@router.post("/gift", summary="Tặng Lá cho bạn đồng hành", dependencies=_mutation)
def gift(req: GiftRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return {"balance": gift_leaves(session, user.id, req.link_id, req.amount)}
    except (ValueError, LookupError) as exc:
        raise _bad(exc) from exc


@router.get("/leaderboard/{challenge_id}", response_model=list[LeaderRow], summary="Bảng xếp hạng Lá tuần này trong thử thách nhóm")
def leaderboard(challenge_id: int, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return group_leaderboard(session, user.id, challenge_id)
    except LookupError as exc:
        raise _bad(exc) from exc


@router.get("/prizes", response_model=PrizesOut, summary="Quà minh họa đổi bằng Lá")
def prizes(user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_prizes(session, user.id)


@router.post("/prizes/redeem", response_model=PrizesOut, summary="Đổi quà minh họa", dependencies=_mutation)
def redeem(req: PrizeRequest, user: AuthenticatedUser = Depends(get_current_user), session: Session = Depends(get_session)):
    try:
        return redeem_prize(session, user.id, req.prize_key)
    except (ValueError, LookupError) as exc:
        raise _bad(exc) from exc
