"""
src/backend/services/rewards_service.py
Phần thưởng để người dùng có động lực hoàn thành nhiệm vụ và mở app mỗi ngày:

1. Điểm "Lá" + 3 nhiệm vụ mỗi ngày (chọn theo người dùng & ngày, kiểm tra từ dữ liệu thật).
2. Vườn của tôi: cây lớn dần theo số ngày có tick món (bỏ lỡ chỉ đứng yên, không héo).
3. Huy hiệu thưởng Lá và mở khóa vật phẩm dùng được (giữ chuỗi, khung ảnh, chậu cây, giao diện...).
4. Cửa hàng đổi Lá (không có gì phải trả tiền thật).
5. Cấp độ theo tổng Lá kiếm được, mỗi cấp có quyền lợi.
6. Cộng đồng: tặng Lá cho bạn đồng hành, thưởng khi cả nhóm hoàn thành thử thách, bảng xếp hạng tự chọn.
7. Đổi quà minh họa: thiết bị điện tử giả tưởng (chưa phải quà thật).

Nguyên tắc: không thưởng cho việc ăn nhiều hơn (chỉ ăn đúng thực đơn, ghi chú, đều đặn); không trừ Lá khi lỡ ngày.
"""

from __future__ import annotations

import random
import secrets
import zlib
from datetime import UTC, date, datetime, timedelta

from pydantic import BaseModel
from sqlmodel import Session, col, func, select

from src.backend.models.schema import (
    BuddyLink,
    GroupChallengeMember,
    LeafTransaction,
    Meal,
    OwnedItem,
    PrizeRedemption,
    RewardProfile,
    StreakFreezeDay,
    User,
    get_vn_today,
)
from src.backend.services.challenge_service import DayStat, _daily_stats, get_challenges
from src.backend.services.diary_service import _plan_days

# ---------------------------------------------------------------------------
# 1. Nhiệm vụ mỗi ngày
# ---------------------------------------------------------------------------

QUESTS: dict[str, dict] = {
    "breakfast": {"title": "Chụp món bữa sáng", "points": 10, "needs_plan": True},
    "lunch": {"title": "Chụp món bữa trưa", "points": 10, "needs_plan": True},
    "dinner": {"title": "Chụp món bữa tối", "points": 10, "needs_plan": True},
    "three_dishes": {"title": "Chụp 3 món theo thực đơn", "points": 10, "needs_plan": True},
    "note": {"title": "Viết ghi chú cho 1 món", "points": 5, "needs_plan": True},
    "veg": {"title": "Ăn món rau trong thực đơn", "points": 10, "needs_plan": True},
    "full_day": {"title": "Chụp đủ món cả ngày", "points": 20, "needs_plan": True},
    "plan_tomorrow": {"title": "Đồng ý thực đơn ngày mai", "points": 5, "needs_plan": False},
    "plan_today": {"title": "Đồng ý thực đơn hôm nay", "points": 10, "needs_plan": False},
}
BONUS_ALL_QUESTS = 15


def _quest_done(key: str, s: DayStat | None, covered: set[str], day: date) -> bool:
    if key == "plan_today":
        return day.isoformat() in covered
    if key == "plan_tomorrow":
        return (day + timedelta(days=1)).isoformat() in covered
    if s is None:
        return False
    meals = {mt for mt, _ in s.ticked}
    return {
        "breakfast": "breakfast" in meals,
        "lunch": "lunch" in meals,
        "dinner": "dinner" in meals,
        "three_dishes": len(s.ticked & s.planned) >= 3,
        "note": s.notes >= 1,
        "veg": s.veg,
        "full_day": s.full,
    }.get(key, False)


def daily_quest_keys(user_id: int, day: date, has_plan: bool) -> list[str]:
    """3 nhiệm vụ cố định trong ngày (cùng người, cùng ngày luôn ra cùng bộ)."""
    if not has_plan:
        return ["plan_today", "plan_tomorrow", "note"]
    rnd = random.Random(zlib.crc32(f"{user_id}:{day.isoformat()}".encode()))
    core = rnd.sample(["breakfast", "lunch", "dinner", "three_dishes"], 1)
    extra = rnd.sample(["note", "veg", "plan_tomorrow", "full_day"], 2)
    return core + extra


# ---------------------------------------------------------------------------
# 2. Vườn, 5. Cấp độ
# ---------------------------------------------------------------------------

GARDEN_STAGES = [(0, "Hạt mầm"), (3, "Mầm non"), (10, "Cây non"), (25, "Cây ra hoa"), (50, "Cây ra quả"), (100, "Cây cổ thụ")]

LEVELS = [
    (0, "Mầm non", "Bắt đầu hành trình"),
    (100, "Người tập ăn lành", "Mua tối đa 3 lượt giữ chuỗi mỗi tháng"),
    (300, "Bạn bếp chăm chỉ", "Giảm 10% giá vật phẩm trong cửa hàng"),
    (700, "Đầu bếp nhà", "Tham gia tối đa 5 thử thách nhóm cùng lúc"),
    (1500, "Chuyên gia bếp Việt", "Nhận miễn phí giao diện Hoàng kim"),
    (3000, "Bậc thầy dinh dưỡng", "Giảm 20% giá vật phẩm trong cửa hàng"),
]


def level_for(lifetime: int) -> int:
    return max(i for i, (need, _, _) in enumerate(LEVELS) if lifetime >= need)


def shop_discount(level: int) -> float:
    return 0.2 if level >= 5 else 0.1 if level >= 2 else 0.0


def freeze_monthly_limit(level: int) -> int:
    return 3 if level >= 1 else 2


def max_active_groups(level: int) -> int:
    return 5 if level >= 3 else 3


# ---------------------------------------------------------------------------
# 3. & 4. Vật phẩm, huy hiệu mở khóa
# ---------------------------------------------------------------------------

ITEMS: dict[str, dict] = {
    "freeze": {"name": "Giữ chuỗi", "category": "freeze", "price": 50, "description": "Lỡ ghi bữa một ngày vẫn không mất chuỗi."},
    "pot_clay": {"name": "Chậu đất nung", "category": "pot", "price": 0, "description": "Chậu mặc định của vườn."},
    "pot_wood": {"name": "Chậu gỗ", "category": "pot", "price": 60, "description": "Chậu gỗ mộc mạc."},
    "pot_ceramic": {"name": "Chậu gốm men xanh", "category": "pot", "price": 90, "description": "Chậu gốm men xanh ngọc."},
    "pot_gold": {"name": "Chậu vàng", "category": "pot", "price": 200, "description": "Chậu vàng lấp lánh."},
    "deco_butterfly": {"name": "Bướm vàng", "category": "deco", "price": 50, "description": "Một chú bướm bay quanh cây."},
    "deco_fence": {"name": "Hàng rào gỗ", "category": "deco", "price": 40, "description": "Hàng rào nhỏ quanh chậu."},
    "frame_leaf": {"name": "Khung lá xanh", "category": "frame", "price": 70, "description": "Khung cho ảnh tổng kết tuần khi chia sẻ."},
    "frame_sunset": {"name": "Khung hoàng hôn", "category": "frame", "price": 70, "description": "Khung cam hồng cho ảnh tổng kết tuần."},
    "frame_gold": {"name": "Khung vàng", "category": "frame", "price": None, "description": "Chỉ mở khóa bằng huy hiệu Tuần hoàn hảo."},
    "theme_ocean": {"name": "Giao diện Biển xanh", "category": "theme", "price": 120, "description": "Đổi màu chủ đạo của app sang xanh biển."},
    "theme_sunset": {"name": "Giao diện Hoàng hôn", "category": "theme", "price": 120, "description": "Đổi màu chủ đạo của app sang cam."},
    "theme_royal": {"name": "Giao diện Hoàng kim", "category": "theme", "price": 300, "description": "Màu vàng đồng sang trọng."},
    "taste_report": {"name": "Phân tích khẩu vị", "category": "feature", "price": None, "description": "Coach phân tích khẩu vị chi tiết từ ghi chú của bạn."},
}

# Huy hiệu -> (+Lá, vật phẩm mở khóa)
BADGE_REWARDS: dict[str, tuple[int, str]] = {
    "breakfast7": (30, "freeze"),
    "veg5": (30, "deco_butterfly"),
    "perfect7": (40, "frame_gold"),
    "plan21": (40, "pot_ceramic"),
    "collector50": (30, "pot_wood"),
    "collector200": (50, "theme_ocean"),
    "notes20": (30, "taste_report"),
}
GROUP_WIN_LEAVES = 50

# ---------------------------------------------------------------------------
# 7. Quà minh họa (thiết bị điện tử giả tưởng)
# ---------------------------------------------------------------------------

PRIZES: dict[str, dict] = {
    "powerbank": {"name": "Sạc dự phòng LeafCharge 10.000 mAh", "icon": "battery", "cost": 600},
    "mouse": {"name": "Chuột không dây SproutClick", "icon": "mouse", "cost": 800},
    "speaker": {"name": "Loa bluetooth BeetBox Mini", "icon": "speaker", "cost": 1200},
    "earbuds": {"name": "Tai nghe không dây LeafPods", "icon": "headphones", "cost": 1500},
    "keyboard": {"name": "Bàn phím cơ GreenKeys 75%", "icon": "keyboard", "cost": 2000},
    "watch": {"name": "Đồng hồ thông minh NutriBand", "icon": "watch", "cost": 2500},
}

GIFT_AMOUNTS = (10, 20, 50)
GIFT_DAILY_LIMIT = 100


# ---------------------------------------------------------------------------
# Sổ Lá
# ---------------------------------------------------------------------------


def balance(session: Session, user_id: int) -> int:
    return int(session.exec(select(func.coalesce(func.sum(LeafTransaction.amount), 0)).where(LeafTransaction.user_id == user_id)).one())


def lifetime_earned(session: Session, user_id: int) -> int:
    """Tổng Lá kiếm được từ hoạt động (không tính Lá được tặng) – dùng để tính cấp độ."""
    return int(session.exec(
        select(func.coalesce(func.sum(LeafTransaction.amount), 0)).where(
            LeafTransaction.user_id == user_id, LeafTransaction.amount > 0, LeafTransaction.kind != "gift_in"
        )
    ).one())


def _credit(session: Session, user_id: int, amount: int, kind: str, ref: str, note: str) -> bool:
    exists = session.exec(select(LeafTransaction).where(LeafTransaction.user_id == user_id, LeafTransaction.ref == ref)).first()
    if exists:
        return False
    session.add(LeafTransaction(user_id=user_id, amount=amount, kind=kind, ref=ref, note=note))
    return True


def _grant_item(session: Session, user_id: int, item_key: str, qty: int = 1) -> None:
    row = session.exec(select(OwnedItem).where(OwnedItem.user_id == user_id, OwnedItem.item_key == item_key)).first()
    if row is None:
        session.add(OwnedItem(user_id=user_id, item_key=item_key, quantity=qty))
    elif ITEMS.get(item_key, {}).get("category") == "freeze":
        row.quantity += qty
        session.add(row)


def _profile(session: Session, user_id: int) -> RewardProfile:
    row = session.exec(select(RewardProfile).where(RewardProfile.user_id == user_id)).first()
    if row is None:
        row = RewardProfile(user_id=user_id)
        session.add(row)
        session.flush()
    return row


def _owned(session: Session, user_id: int) -> dict[str, int]:
    rows = session.exec(select(OwnedItem).where(OwnedItem.user_id == user_id)).all()
    out = {r.item_key: r.quantity for r in rows}
    out.setdefault("pot_clay", 1)
    return out


# ---------------------------------------------------------------------------
# Tóm tắt & nhận thưởng
# ---------------------------------------------------------------------------


class QuestOut(BaseModel):
    key: str
    title: str
    points: int
    done: bool
    claimed: bool


class LevelOut(BaseModel):
    index: int
    name: str
    perk: str
    lifetime: int
    next_name: str | None
    next_at: int | None
    perks_unlocked: list[str]


class GardenOut(BaseModel):
    stage: int
    stage_name: str
    watered_days: int
    next_stage_at: int | None
    next_stage_name: str | None
    watered_today: bool
    pot: str
    deco: str | None


class BadgeRewardOut(BaseModel):
    badge_id: str
    title: str
    leaves: int
    item_key: str
    item_name: str
    earned: bool


class EarnedOut(BaseModel):
    amount: int
    note: str


class TransactionOut(BaseModel):
    amount: int
    note: str
    created_at: datetime


class RewardsSummary(BaseModel):
    today: date
    balance: int
    level: LevelOut
    quests: list[QuestOut]
    bonus: QuestOut
    garden: GardenOut
    freezes: int
    freeze_days: list[date]
    owned: list[str]
    equipped: dict[str, str | None]
    leaderboard_opt_in: bool
    badge_rewards: list[BadgeRewardOut]
    history: list[TransactionOut]
    earned_now: list[EarnedOut] = []


def _level_out(lifetime: int) -> LevelOut:
    idx = level_for(lifetime)
    nxt = LEVELS[idx + 1] if idx + 1 < len(LEVELS) else None
    return LevelOut(
        index=idx, name=LEVELS[idx][1], perk=LEVELS[idx][2], lifetime=lifetime,
        next_name=nxt[1] if nxt else None, next_at=nxt[0] if nxt else None,
        perks_unlocked=[p for i, (_, _, p) in enumerate(LEVELS) if 0 < i <= idx],
    )


def _garden(stats: dict[date, DayStat], freeze_days: set[date], today: date, profile: RewardProfile) -> GardenOut:
    watered = {d for d, s in stats.items() if s.ticked and d <= today} | {d for d in freeze_days if d <= today}
    n = len(watered)
    stage = max(i for i, (need, _) in enumerate(GARDEN_STAGES) if n >= need)
    nxt = GARDEN_STAGES[stage + 1] if stage + 1 < len(GARDEN_STAGES) else None
    return GardenOut(stage=stage, stage_name=GARDEN_STAGES[stage][1], watered_days=n,
                     next_stage_at=nxt[0] if nxt else None, next_stage_name=nxt[1] if nxt else None,
                     watered_today=today in watered, pot=profile.pot, deco=profile.deco)


def _apply_freeze(session: Session, user_id: int, today: date) -> date | None:
    """Tự dùng 1 lượt giữ chuỗi nếu hôm qua chưa ghi bữa mà chuỗi trước đó đang có (không dùng cho ngày quá xa)."""
    owned = session.exec(select(OwnedItem).where(OwnedItem.user_id == user_id, OwnedItem.item_key == "freeze")).first()
    if owned is None or owned.quantity <= 0:
        return None
    yesterday, before = today - timedelta(days=1), today - timedelta(days=2)
    freezes = set(session.exec(select(StreakFreezeDay.day).where(StreakFreezeDay.user_id == user_id)).all())
    meals = session.exec(select(Meal.logged_at).where(
        Meal.user_id == user_id,
        Meal.logged_at >= datetime.combine(before - timedelta(days=1), datetime.min.time(), tzinfo=UTC),
    )).all()
    logged = {((dt if dt.tzinfo else dt.replace(tzinfo=UTC)) + timedelta(hours=7)).date() for dt in meals}
    if yesterday in logged or yesterday in freezes:
        return None
    if before not in logged and before not in freezes:
        return None  # chuỗi đã đứt từ trước: không tốn lượt giữ chuỗi
    owned.quantity -= 1
    session.add(owned)
    session.add(StreakFreezeDay(user_id=user_id, day=yesterday))
    return yesterday


def claim_rewards(session: Session, user_id: int) -> list[EarnedOut]:
    """Cộng Lá cho nhiệm vụ / huy hiệu / thử thách nhóm đã hoàn thành (không cộng trùng) và tự dùng giữ chuỗi."""
    today = get_vn_today()
    earned: list[EarnedOut] = []
    stats = _daily_stats(session, user_id)
    covered = set(_plan_days(session, user_id))
    s = stats.get(today)
    keys = daily_quest_keys(user_id, today, today.isoformat() in covered)
    done_keys = [k for k in keys if _quest_done(k, s, covered, today)]
    for k in done_keys:
        q = QUESTS[k]
        if _credit(session, user_id, q["points"], "quest", f"quest:{today.isoformat()}:{k}", q["title"]):
            earned.append(EarnedOut(amount=q["points"], note=q["title"]))
    if len(done_keys) == len(keys) and _credit(session, user_id, BONUS_ALL_QUESTS, "bonus", f"quest:{today.isoformat()}:bonus", "Hoàn thành cả 3 nhiệm vụ"):
        earned.append(EarnedOut(amount=BONUS_ALL_QUESTS, note="Hoàn thành cả 3 nhiệm vụ"))

    for c in get_challenges(session, user_id).challenges:
        reward = BADGE_REWARDS.get(c.id)
        if c.badge_earned_on and reward:
            leaves, item = reward
            if _credit(session, user_id, leaves, "badge", f"badge:{c.id}", f"Huy hiệu {c.title}"):
                _grant_item(session, user_id, item)
                earned.append(EarnedOut(amount=leaves, note=f"Huy hiệu {c.title} · mở khóa {ITEMS[item]['name']}"))

    from src.backend.services.group_challenge_service import list_groups

    for g in list_groups(session, user_id):
        if g.completed and _credit(session, user_id, GROUP_WIN_LEAVES, "group", f"group:{g.id}", f"Cả nhóm hoàn thành: {g.title}"):
            earned.append(EarnedOut(amount=GROUP_WIN_LEAVES, note=f"Cả nhóm hoàn thành: {g.title}"))

    # Quyền lợi cấp 5: giao diện Hoàng kim miễn phí
    if level_for(lifetime_earned(session, user_id) + sum(e.amount for e in earned)) >= 4:
        _grant_item(session, user_id, "theme_royal")

    applied = _apply_freeze(session, user_id, today)
    if applied:
        earned.append(EarnedOut(amount=0, note=f"Đã dùng 1 lượt giữ chuỗi cho ngày {applied.strftime('%d/%m')}"))
    session.commit()
    return earned


def get_summary(session: Session, user_id: int, earned_now: list[EarnedOut] | None = None) -> RewardsSummary:
    today = get_vn_today()
    stats = _daily_stats(session, user_id)
    covered = set(_plan_days(session, user_id))
    keys = daily_quest_keys(user_id, today, today.isoformat() in covered)
    claimed = set(session.exec(select(LeafTransaction.ref).where(
        LeafTransaction.user_id == user_id, col(LeafTransaction.ref).startswith(f"quest:{today.isoformat()}:")
    )).all())
    quests = [QuestOut(key=k, title=QUESTS[k]["title"], points=QUESTS[k]["points"],
                       done=_quest_done(k, stats.get(today), covered, today),
                       claimed=f"quest:{today.isoformat()}:{k}" in claimed) for k in keys]
    bonus = QuestOut(key="bonus", title="Hoàn thành cả 3 nhiệm vụ", points=BONUS_ALL_QUESTS,
                     done=all(q.done for q in quests), claimed=f"quest:{today.isoformat()}:bonus" in claimed)
    profile = _profile(session, user_id)
    freeze_days = set(session.exec(select(StreakFreezeDay.day).where(StreakFreezeDay.user_id == user_id)).all())
    owned = _owned(session, user_id)
    earned_badges = {c.id for c in get_challenges(session, user_id).challenges if c.badge_earned_on}
    titles = {c.id: c.title for c in get_challenges(session, user_id).challenges}
    history = session.exec(
        select(LeafTransaction).where(LeafTransaction.user_id == user_id).order_by(col(LeafTransaction.created_at).desc()).limit(15)
    ).all()
    session.commit()
    return RewardsSummary(
        today=today,
        balance=balance(session, user_id),
        level=_level_out(lifetime_earned(session, user_id)),
        quests=quests,
        bonus=bonus,
        garden=_garden(stats, freeze_days, today, profile),
        freezes=owned.get("freeze", 0),
        freeze_days=sorted(d for d in freeze_days if d > today - timedelta(days=30)),
        owned=sorted(k for k, q in owned.items() if q > 0 and k != "freeze"),
        equipped={"pot": profile.pot, "deco": profile.deco, "frame": profile.frame, "theme": profile.theme},
        leaderboard_opt_in=profile.leaderboard_opt_in,
        badge_rewards=[BadgeRewardOut(badge_id=b, title=titles.get(b, b), leaves=leaves, item_key=item, item_name=ITEMS[item]["name"], earned=b in earned_badges)
                       for b, (leaves, item) in BADGE_REWARDS.items()],
        history=[TransactionOut(amount=t.amount, note=t.note, created_at=t.created_at) for t in history],
        earned_now=earned_now or [],
    )


# ---------------------------------------------------------------------------
# Cửa hàng
# ---------------------------------------------------------------------------


class ShopItemOut(BaseModel):
    key: str
    name: str
    category: str
    description: str
    price: int | None  # None: chỉ mở khóa bằng huy hiệu / cấp độ
    base_price: int | None
    owned: bool
    quantity: int
    equipped: bool
    can_buy: bool
    reason: str | None


class ShopOut(BaseModel):
    balance: int
    discount_pct: int
    freeze_bought_this_month: int
    freeze_monthly_limit: int
    items: list[ShopItemOut]


def _freeze_bought_this_month(session: Session, user_id: int, today: date) -> int:
    return int(session.exec(select(func.count(LeafTransaction.id)).where(
        LeafTransaction.user_id == user_id, LeafTransaction.kind == "shop",
        col(LeafTransaction.ref).startswith(f"shop:freeze:{today.strftime('%Y-%m')}"),
    )).one())


def get_shop(session: Session, user_id: int) -> ShopOut:
    today = get_vn_today()
    lvl = level_for(lifetime_earned(session, user_id))
    disc = shop_discount(lvl)
    bal = balance(session, user_id)
    owned = _owned(session, user_id)
    prof = _profile(session, user_id)
    equipped = {prof.pot, prof.deco, prof.frame, prof.theme}
    fb, flimit = _freeze_bought_this_month(session, user_id, today), freeze_monthly_limit(lvl)
    items: list[ShopItemOut] = []
    for key, it in ITEMS.items():
        base = it["price"]
        price = None if base is None else (base if key == "freeze" or base == 0 else round(base * (1 - disc)))
        is_owned = owned.get(key, 0) > 0 and key != "freeze"
        reason = None
        if base is None and not is_owned:
            reason = "Mở khóa bằng huy hiệu"
        elif key == "freeze" and fb >= flimit:
            reason = f"Đã mua đủ {flimit} lượt tháng này"
        elif price is not None and not is_owned and bal < price:
            reason = f"Cần thêm {price - bal} Lá"
        items.append(ShopItemOut(
            key=key, name=it["name"], category=it["category"], description=it["description"], price=price, base_price=base,
            owned=is_owned or key == "pot_clay", quantity=owned.get(key, 0), equipped=key in equipped,
            can_buy=reason is None and price is not None and not is_owned and price > 0, reason=reason,
        ))
    session.commit()
    return ShopOut(balance=bal, discount_pct=round(disc * 100), freeze_bought_this_month=fb, freeze_monthly_limit=flimit, items=items)


def buy_item(session: Session, user_id: int, item_key: str) -> ShopOut:
    shop = get_shop(session, user_id)
    item = next((i for i in shop.items if i.key == item_key), None)
    if item is None:
        raise ValueError("Không có vật phẩm này.")
    if not item.can_buy or item.price is None:
        raise ValueError(item.reason or "Không mua được vật phẩm này.")
    today = get_vn_today()
    ref = f"shop:{item_key}:{today.strftime('%Y-%m')}:{secrets.token_hex(4)}" if item_key == "freeze" else f"shop:{item_key}"
    session.add(LeafTransaction(user_id=user_id, amount=-item.price, kind="shop", ref=ref, note=f"Mua {item.name}"))
    _grant_item(session, user_id, item_key)
    session.commit()
    return get_shop(session, user_id)


def equip_item(session: Session, user_id: int, item_key: str | None, category: str) -> RewardsSummary:
    if category not in ("pot", "deco", "frame", "theme"):
        raise ValueError("Loại vật phẩm không hợp lệ.")
    prof = _profile(session, user_id)
    if item_key is not None:
        it = ITEMS.get(item_key)
        if it is None or it["category"] != category or _owned(session, user_id).get(item_key, 0) <= 0:
            raise ValueError("Bạn chưa có vật phẩm này.")
    if category == "pot":
        prof.pot = item_key or "pot_clay"
    else:
        setattr(prof, category, item_key)
    session.add(prof)
    session.commit()
    return get_summary(session, user_id)


def set_leaderboard_opt_in(session: Session, user_id: int, on: bool) -> RewardsSummary:
    prof = _profile(session, user_id)
    prof.leaderboard_opt_in = on
    session.add(prof)
    session.commit()
    return get_summary(session, user_id)


# ---------------------------------------------------------------------------
# 6. Cộng đồng
# ---------------------------------------------------------------------------


def gift_leaves(session: Session, user_id: int, link_id: int, amount: int) -> int:
    if amount not in GIFT_AMOUNTS:
        raise ValueError("Số Lá tặng không hợp lệ.")
    link = session.get(BuddyLink, link_id)
    if link is None or user_id not in (link.user_low_id, link.user_high_id):
        raise LookupError("Không tìm thấy bạn đồng hành này.")
    other = link.user_high_id if link.user_low_id == user_id else link.user_low_id
    today = get_vn_today()
    start = datetime.combine(today, datetime.min.time(), tzinfo=UTC) - timedelta(hours=7)
    sent = -int(session.exec(select(func.coalesce(func.sum(LeafTransaction.amount), 0)).where(
        LeafTransaction.user_id == user_id, LeafTransaction.kind == "gift_out", LeafTransaction.created_at >= start
    )).one())
    if sent + amount > GIFT_DAILY_LIMIT:
        raise ValueError(f"Mỗi ngày tặng tối đa {GIFT_DAILY_LIMIT} Lá.")
    if balance(session, user_id) < amount:
        raise ValueError("Bạn chưa đủ Lá để tặng.")
    token = secrets.token_hex(6)
    sender = session.get(User, user_id)
    receiver = session.get(User, other)
    name = lambda u: (u.full_name or u.username or "bạn").strip()[:40] if u else "bạn"  # noqa: E731
    session.add(LeafTransaction(user_id=user_id, amount=-amount, kind="gift_out", ref=f"gift_out:{token}", note=f"Tặng {name(receiver)}"))
    session.add(LeafTransaction(user_id=other, amount=amount, kind="gift_in", ref=f"gift_in:{token}", note=f"{name(sender)} tặng bạn"))
    session.commit()
    return balance(session, user_id)


def user_level(session: Session, user_id: int) -> tuple[int, str]:
    idx = level_for(lifetime_earned(session, user_id))
    return idx, LEVELS[idx][1]


class LeaderRow(BaseModel):
    name: str
    is_me: bool
    leaves: int


def group_leaderboard(session: Session, user_id: int, challenge_id: int) -> list[LeaderRow]:
    """Lá kiếm được tuần này (không tính quà tặng) của các thành viên ĐÃ BẬT bảng xếp hạng."""
    member_ids = session.exec(select(GroupChallengeMember.user_id).where(
        GroupChallengeMember.challenge_id == challenge_id, GroupChallengeMember.left == False  # noqa: E712
    )).all()
    if user_id not in member_ids:
        raise LookupError("Bạn không ở trong thử thách này.")
    today = get_vn_today()
    since = datetime.combine(today - timedelta(days=today.weekday()), datetime.min.time(), tzinfo=UTC) - timedelta(hours=7)
    rows: list[LeaderRow] = []
    for uid in member_ids:
        prof = session.exec(select(RewardProfile).where(RewardProfile.user_id == uid)).first()
        if prof is None or not prof.leaderboard_opt_in:
            continue
        leaves = int(session.exec(select(func.coalesce(func.sum(LeafTransaction.amount), 0)).where(
            LeafTransaction.user_id == uid, LeafTransaction.amount > 0, LeafTransaction.kind != "gift_in",
            LeafTransaction.created_at >= since,
        )).one())
        u = session.get(User, uid)
        rows.append(LeaderRow(name=(u.full_name or u.username or "Bạn").strip()[:40] if u else "Bạn", is_me=uid == user_id, leaves=leaves))
    return sorted(rows, key=lambda r: -r.leaves)


# ---------------------------------------------------------------------------
# 7. Đổi quà minh họa
# ---------------------------------------------------------------------------


class PrizeOut(BaseModel):
    key: str
    name: str
    icon: str
    cost: int
    can_redeem: bool


class RedemptionOut(BaseModel):
    prize_name: str
    icon: str
    cost: int
    code: str
    created_at: datetime


class PrizesOut(BaseModel):
    balance: int
    prizes: list[PrizeOut]
    redemptions: list[RedemptionOut]


def get_prizes(session: Session, user_id: int) -> PrizesOut:
    bal = balance(session, user_id)
    rows = session.exec(select(PrizeRedemption).where(PrizeRedemption.user_id == user_id).order_by(col(PrizeRedemption.created_at).desc())).all()
    return PrizesOut(
        balance=bal,
        prizes=[PrizeOut(key=k, name=p["name"], icon=p["icon"], cost=p["cost"], can_redeem=bal >= p["cost"]) for k, p in PRIZES.items()],
        redemptions=[RedemptionOut(prize_name=PRIZES.get(r.prize_key, {}).get("name", r.prize_key), icon=PRIZES.get(r.prize_key, {}).get("icon", "gift"),
                                   cost=r.cost, code=r.code, created_at=r.created_at) for r in rows],
    )


def redeem_prize(session: Session, user_id: int, prize_key: str) -> PrizesOut:
    prize = PRIZES.get(prize_key)
    if prize is None:
        raise ValueError("Không có phần quà này.")
    if balance(session, user_id) < prize["cost"]:
        raise ValueError("Bạn chưa đủ Lá để đổi phần quà này.")
    code = "NS-" + secrets.token_hex(3).upper()
    session.add(PrizeRedemption(user_id=user_id, prize_key=prize_key, cost=prize["cost"], code=code))
    session.add(LeafTransaction(user_id=user_id, amount=-prize["cost"], kind="prize", ref=f"prize:{code}", note=f"Đổi {prize['name']}"))
    session.commit()
    return get_prizes(session, user_id)


__all__ = [
    "BADGE_REWARDS", "GIFT_AMOUNTS", "ITEMS", "LEVELS", "PRIZES", "QUESTS", "balance", "buy_item", "claim_rewards",
    "daily_quest_keys", "equip_item", "get_prizes", "get_shop", "get_summary", "gift_leaves", "group_leaderboard",
    "lifetime_earned", "max_active_groups", "redeem_prize", "set_leaderboard_opt_in", "user_level",
]
