"""Kiểm thử phần thưởng: nhiệm vụ & Lá, huy hiệu mở khóa, giữ chuỗi, cấp độ, cửa hàng, tặng Lá, quà minh họa."""
import json
from datetime import UTC, date, datetime, time, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from src.backend.models.schema import (
    BuddyLink,
    LeafTransaction,
    Meal,
    MealChecklistEntry,
    MealPlan,
    OwnedItem,
    RewardProfile,
    StreakFreezeDay,
    User,
)
from src.backend.services import (
    challenge_service,
    diary_service,
    group_challenge_service,
    habit_service,
    rewards_service,
)
from src.backend.services.rewards_service import (
    balance,
    buy_item,
    claim_rewards,
    daily_quest_keys,
    equip_item,
    get_prizes,
    get_shop,
    get_summary,
    gift_leaves,
    group_leaderboard,
    level_for,
    redeem_prize,
    set_leaderboard_opt_in,
)

TODAY = date(2026, 11, 30)


@pytest.fixture()
def session(monkeypatch):
    for mod in (rewards_service, challenge_service, diary_service, group_challenge_service, habit_service):
        if hasattr(mod, "get_vn_today"):
            monkeypatch.setattr(mod, "get_vn_today", lambda: TODAY)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        for uid in (1, 2):
            s.add(User(id=uid, username=f"u{uid}", email=f"u{uid}@example.com", password_hash="x", full_name=f"Bạn {uid}"))
        plan = {"plan": [{"date": (TODAY - timedelta(days=i)).isoformat(), "meals": [
            {"meal_type": mt, "items": [{"food_id": fid, "food_name": n, "role": role}]}
            for mt, fid, n, role in [("breakfast", 1, "Phở", "main"), ("lunch", 2, "Rau muống", "veg"), ("dinner", 3, "Cá kho", "protein")]
        ]} for i in range(10)]}
        s.add(MealPlan(user_id=1, start_date=(TODAY - timedelta(days=9)).isoformat(), days=10, plan_json=json.dumps(plan)))
        s.commit()
        yield s


def _tick_all(s, d, note=None):
    for mt, fid in (("breakfast", 1), ("lunch", 2), ("dinner", 3)):
        s.add(MealChecklistEntry(user_id=1, entry_date=d, meal_type=mt, food_id=fid, food_name="x", note=note, photo=b"x"))
    s.commit()


def test_quests_are_stable_and_claimed_once(session):
    keys = daily_quest_keys(1, TODAY, True)
    assert keys == daily_quest_keys(1, TODAY, True) and len(set(keys)) == 3
    assert daily_quest_keys(1, TODAY, False) == ["plan_today", "plan_tomorrow", "note"]
    _tick_all(session, TODAY, note="ngon")
    earned = claim_rewards(session, 1)
    s = get_summary(session, 1)
    done = [q for q in s.quests if q.done]
    assert all(q.claimed for q in done) and sum(e.amount for e in earned if "Huy hiệu" not in e.note) >= sum(q.points for q in done)
    before = balance(session, 1)
    claim_rewards(session, 1)
    assert balance(session, 1) == before  # không cộng trùng


def test_badge_gives_leaves_and_unlocks_item(session):
    for i in range(7):  # 7 ngày liên tiếp có bữa sáng -> huy hiệu "Bữa sáng đều đặn" -> +30 Lá, 1 giữ chuỗi
        _tick_all(session, TODAY - timedelta(days=i))
    earned = claim_rewards(session, 1)
    assert any("Bữa sáng đều đặn" in e.note and e.amount == 30 for e in earned)
    assert session.exec(select(OwnedItem).where(OwnedItem.item_key == "freeze")).first().quantity == 1
    br = {b.badge_id: b for b in get_summary(session, 1).badge_rewards}
    assert br["breakfast7"].earned and br["breakfast7"].item_name == "Giữ chuỗi"


def test_freeze_saves_streak_once(session):
    session.add(OwnedItem(user_id=1, item_key="freeze", quantity=1))
    # có bữa 2 ngày trước, hôm qua quên -> dùng giữ chuỗi
    session.add(Meal(user_id=1, meal_type="Trưa", logged_at=datetime.combine(TODAY - timedelta(days=2), time(5), tzinfo=UTC)))
    session.commit()
    earned = claim_rewards(session, 1)
    assert any("giữ chuỗi" in e.note for e in earned)
    assert session.exec(select(StreakFreezeDay)).one().day == TODAY - timedelta(days=1)
    assert habit_service.calculate_user_streak(session, 1, TODAY)["current_streak"] == 2
    claim_rewards(session, 1)
    assert len(session.exec(select(StreakFreezeDay)).all()) == 1


def test_shop_buy_equip_and_level_discount(session):
    session.add(LeafTransaction(user_id=1, amount=400, kind="quest", ref="seed", note="seed"))
    session.commit()
    assert level_for(400) == 2
    shop = get_shop(session, 1)
    assert shop.discount_pct == 10
    wood = next(i for i in shop.items if i.key == "pot_wood")
    assert wood.price == 54 and wood.can_buy
    gold_frame = next(i for i in shop.items if i.key == "frame_gold")
    assert not gold_frame.can_buy and gold_frame.reason == "Mở khóa bằng huy hiệu"
    buy_item(session, 1, "pot_wood")
    assert balance(session, 1) == 346
    with pytest.raises(ValueError):
        buy_item(session, 1, "pot_wood")  # đã có
    assert equip_item(session, 1, "pot_wood", "pot").equipped["pot"] == "pot_wood"
    with pytest.raises(ValueError):
        equip_item(session, 1, "theme_ocean", "theme")  # chưa có
    for _ in range(3):
        buy_item(session, 1, "freeze")  # cấp >= 1: 3 lượt/tháng
    with pytest.raises(ValueError, match="tháng"):
        buy_item(session, 1, "freeze")


def test_gift_leaderboard_and_prizes(session):
    session.add(BuddyLink(id=5, user_low_id=1, user_high_id=2))
    session.add(LeafTransaction(user_id=1, amount=900, kind="quest", ref="seed", note="seed"))
    session.commit()
    assert gift_leaves(session, 1, 5, 50) == 850
    assert balance(session, 2) == 50
    with pytest.raises(ValueError):
        gift_leaves(session, 1, 5, 33)
    gift_leaves(session, 1, 5, 50)
    with pytest.raises(ValueError, match="tối đa"):
        gift_leaves(session, 1, 5, 10)
    assert get_summary(session, 2).level.index == 0  # Lá được tặng không tính cấp độ

    # bảng xếp hạng: chỉ người đã bật
    [g] = group_challenge_service.create_group(session, 1, "active_days", [5])
    set_leaderboard_opt_in(session, 1, True)
    assert [r.name for r in group_leaderboard(session, 1, g.id)] == ["Bạn 1"]

    out = redeem_prize(session, 1, "mouse")
    assert out.balance == 0 and out.redemptions[0].code.startswith("NS-")
    with pytest.raises(ValueError):
        redeem_prize(session, 1, "powerbank")
    assert [p.can_redeem for p in get_prizes(session, 1).prizes] == [False] * 6
    assert session.exec(select(RewardProfile).where(RewardProfile.user_id == 1)).one().leaderboard_opt_in
