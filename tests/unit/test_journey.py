"""Kiểm thử Hành trình: 'Ngày này…' và các cột mốc kèm ngày đạt."""
import json
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import Goal, MealChecklistEntry, MealPlan, User, WeightLog
from src.backend.services import challenge_service, journey_service
from src.backend.services.journey_service import _same_day_months_ago, get_journey

TODAY = date(2026, 11, 30)


def test_same_day_months_ago_handles_short_months():
    assert _same_day_months_ago(TODAY, 1) == date(2026, 10, 30)
    assert _same_day_months_ago(TODAY, 12) == date(2025, 11, 30)
    assert _same_day_months_ago(date(2026, 3, 31), 1) is None


@pytest.fixture()
def session(monkeypatch):
    for mod in (journey_service, challenge_service):
        monkeypatch.setattr(mod, "get_vn_today", lambda: TODAY)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=1, username="u1", email="u1@example.com", password_hash="x"))
        s.add(Goal(user_id=1, target_weight=66, tdee_calories=2400, goal_type="lose_weight"))
        start = TODAY - timedelta(days=40)
        plan = {"plan": [{"date": (start + timedelta(days=i)).isoformat(), "meals": [
            {"meal_type": "lunch", "items": [{"food_id": 1, "food_name": "Cơm tấm"}]}]} for i in range(41)]}
        s.add(MealPlan(user_id=1, start_date=start.isoformat(), days=41, plan_json=json.dumps(plan)))
        for i in range(31):  # 31 ngày liên tục (21/10–20/11), mỗi ngày 1 món (đủ thực đơn)
            d = start + timedelta(days=i)
            s.add(MealChecklistEntry(user_id=1, entry_date=d, meal_type="lunch", food_id=1, food_name="Cơm tấm",
                                     note="Ngon" if d == TODAY - timedelta(days=31) else None, photo=b"x"))
        s.add(WeightLog(user_id=1, weight_kg=74.0, logged_date=start))
        s.add(WeightLog(user_id=1, weight_kg=72.9, logged_date=start + timedelta(days=20)))
        s.add(WeightLog(user_id=1, weight_kg=71.8, logged_date=start + timedelta(days=30)))
        s.commit()
        yield s


def test_journey_memories_and_milestones(session):
    out = get_journey(session, 1)
    start = TODAY - timedelta(days=40)
    # 1 tháng trước (30/10) có ảnh + ghi chú; 1 tuần trước (23/11) không có (chỉ ghi tới 20/11)
    assert [g.label for g in out.memories] == ["1 tháng trước"]
    assert out.memories[0].photos[0].food_name == "Cơm tấm"
    keys = {m.key: m.date for m in out.milestones}
    assert keys["first_photo"] == start
    assert keys["dishes_10"] == start + timedelta(days=9)
    assert keys["days_30"] == start + timedelta(days=29)
    assert keys["first_full_day"] == start
    assert keys["weight_1"] == start + timedelta(days=20) and keys["weight_2"] == start + timedelta(days=30)
    assert "weight_3" not in keys
    assert out.milestones == sorted(out.milestones, key=lambda m: (m.date, m.key), reverse=True)
    assert out.totals == {"dishes": 31, "active_days": 31, "notes": 1}


def test_empty_journey():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=2, username="u2", email="u2@example.com", password_hash="x"))
        s.commit()
        out = get_journey(s, 2)
    assert out.memories == [] and out.milestones == [] and out.totals["dishes"] == 0
