"""Kiểm thử thử thách & huy hiệu tính từ checklist."""
import json
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import MealChecklistEntry, MealPlan, User
from src.backend.services import challenge_service

TODAY = date(2026, 11, 30)


@pytest.fixture()
def session(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(challenge_service, "get_vn_today", lambda: TODAY)
    with Session(engine) as s:
        s.add(User(id=1, username="u1", email="u1@example.com", password_hash="x"))
        start = TODAY - timedelta(days=9)
        plan = {"plan": [{"date": (start + timedelta(days=i)).isoformat(), "meals": [
            {"meal_type": "breakfast", "items": [{"food_id": 1, "food_name": "Phở", "role": "main"}]},
            {"meal_type": "lunch", "items": [{"food_id": 2, "food_name": "Rau muống", "role": "veg"}]},
        ]} for i in range(10)]}
        s.add(MealPlan(user_id=1, start_date=start.isoformat(), days=10, plan_json=json.dumps(plan)))
        s.commit()
        yield s


def _tick(s, d, meal, fid, note=None):
    s.add(MealChecklistEntry(user_id=1, entry_date=d, meal_type=meal, food_id=fid, food_name="x", note=note, photo=b"x"))


def test_challenge_progress_and_badges(session):
    # 8 ngày liên tiếp (tới hôm qua) chụp đủ cả 2 món; hôm nay chưa chụp
    for i in range(1, 9):
        d = TODAY - timedelta(days=i)
        _tick(session, d, "breakfast", 1, note="ngon")
        _tick(session, d, "lunch", 2)
    session.commit()
    out = {c.id: c for c in challenge_service.get_challenges(session, 1).challenges}
    assert out["breakfast7"].completed and out["breakfast7"].progress == 7
    assert out["perfect7"].badge_earned_on == TODAY - timedelta(days=2)
    assert out["veg5"].progress == 5 and out["veg5"].completed
    assert (out["collector50"].progress, out["collector50"].completed) == (16, False)
    assert out["notes20"].progress == 8


def test_broken_streak_resets_progress_but_keeps_badge(session):
    for i in range(3, 10):
        _tick(session, TODAY - timedelta(days=i), "breakfast", 1)
    session.commit()
    c = {c.id: c for c in challenge_service.get_challenges(session, 1).challenges}["breakfast7"]
    assert c.progress == 0 and not c.completed
    assert c.badge_earned_on == TODAY - timedelta(days=3)
