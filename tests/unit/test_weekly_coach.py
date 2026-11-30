"""Kiểm thử Coach tổng kết tuần: tuần áp dụng, đề xuất mục tiêu theo phần yếu, theo dõi tiến độ."""
import json
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import MealChecklistEntry, MealPlan, User
from src.backend.services.coach_service import goal_week_start, set_weekly_goal, weekly_checkin

WED = date(2026, 12, 2)  # thứ Tư
SUN = date(2026, 12, 6)  # Chủ nhật


def test_goal_week_start():
    assert goal_week_start(WED) == date(2026, 11, 30)  # thứ Hai tuần này
    assert goal_week_start(SUN) == date(2026, 12, 7)  # Chủ nhật: lên kế hoạch cho tuần tới
    assert goal_week_start(date(2026, 11, 30)) == date(2026, 11, 30)


@pytest.fixture()
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=1, username="u1", email="u1@example.com", password_hash="x"))
        start = WED - timedelta(days=9)
        plan = {"plan": [{"date": (start + timedelta(days=i)).isoformat(), "meals": [
            {"meal_type": "breakfast", "items": [{"food_id": 1, "food_name": "Phở", "role": "main"}]},
            {"meal_type": "lunch", "items": [{"food_id": 2, "food_name": "Rau muống", "role": "veg"}]},
        ]} for i in range(14)]}
        s.add(MealPlan(user_id=1, start_date=start.isoformat(), days=14, plan_json=json.dumps(plan)))
        s.commit()
        yield s


def test_pick_stage_suggests_weakest_areas(session):
    # 7 ngày qua: chỉ ăn sáng (chưa ăn rau, chưa ghi chú)
    for i in range(7):
        session.add(MealChecklistEntry(user_id=1, entry_date=WED - timedelta(days=i), meal_type="breakfast", food_id=1, food_name="Phở", photo=b"x"))
    session.commit()
    out = weekly_checkin(session, 1, WED)
    assert out.stage == "pick" and out.goal is None and not out.starts_tomorrow
    keys = [o.key for o in out.options]
    assert "breakfast" not in keys  # đã đạt sẵn
    assert keys[0] in {"veg", "notes", "full_days"}
    assert any("0/7 ngày bạn ăn món rau" in o.reason for o in out.options)
    assert out.summary[0].startswith("7 ngày qua bạn ăn theo thực đơn 7/7 ngày")


def test_tracking_then_done(session):
    out = set_weekly_goal(session, 1, "veg", WED)
    assert out.stage == "tracking" and out.goal and out.goal.value == 0 and out.goal.target == 5
    monday = goal_week_start(WED)
    for i in range(3):
        session.add(MealChecklistEntry(user_id=1, entry_date=monday + timedelta(days=i), meal_type="lunch", food_id=2, food_name="Rau muống", photo=b"x"))
    session.commit()
    out = weekly_checkin(session, 1, WED)
    assert out.goal.value == 3 and out.midweek and "còn 2 nữa" in out.message
    for i in range(3, 5):
        session.add(MealChecklistEntry(user_id=1, entry_date=monday + timedelta(days=i), meal_type="lunch", food_id=2, food_name="Rau muống", photo=b"x"))
    session.commit()
    assert weekly_checkin(session, 1, monday + timedelta(days=4)).stage == "done"


def test_sunday_plans_next_week_and_rejects_unknown_goal(session):
    out = set_weekly_goal(session, 1, "notes", SUN)
    assert out.starts_tomorrow and out.goal_week_start == date(2026, 12, 7) and out.goal.value == 0
    with pytest.raises(ValueError):
        set_weekly_goal(session, 1, "fly", SUN)
