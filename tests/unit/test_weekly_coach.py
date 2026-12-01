"""Kiểm thử Coach tổng kết tuần: tuần áp dụng, đề xuất mục tiêu theo phần yếu, theo dõi tiến độ."""
import json
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import DailySteps, MealChecklistEntry, MealPlan, User, WeightLog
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
    # Tuần qua chưa ăn rau ngày nào -> chỉ tiêu vừa sức 3/7 (không phải 5/7 cứng cho mọi người)
    out = set_weekly_goal(session, 1, "veg", WED)
    assert out.stage == "tracking" and out.goal and out.goal.value == 0 and out.goal.target == 3
    assert out.goal.title == "Ăn món rau 3/7 ngày" and out.goal.category == "Dinh dưỡng"
    for d in (WED, WED + timedelta(days=1)):
        session.add(MealChecklistEntry(user_id=1, entry_date=d, meal_type="lunch", food_id=2, food_name="Rau muống", photo=b"x"))
    session.commit()
    out = weekly_checkin(session, 1, WED + timedelta(days=1))
    assert out.goal.value == 2 and "còn 1 nữa" in out.message
    session.add(MealChecklistEntry(user_id=1, entry_date=WED + timedelta(days=2), meal_type="lunch", food_id=2, food_name="Rau muống", photo=b"x"))
    session.commit()
    assert weekly_checkin(session, 1, WED + timedelta(days=2)).stage == "done"


def test_options_are_diverse_personalized_and_data_based(session):
    # Tuần qua: ăn sáng 2 ngày, có rau 1 ngày, đã ghi cân 1 lần, có số bước
    for i in (1, 3):
        session.add(MealChecklistEntry(user_id=1, entry_date=WED - timedelta(days=i), meal_type="breakfast", food_id=1, food_name="Phở", photo=b"x"))
    session.add(MealChecklistEntry(user_id=1, entry_date=WED - timedelta(days=2), meal_type="lunch", food_id=2, food_name="Rau muống", photo=b"x"))
    session.add(WeightLog(user_id=1, weight_kg=60, logged_date=WED - timedelta(days=1)))
    for i in range(7):
        session.add(DailySteps(user_id=1, day=WED - timedelta(days=i), steps=5000 + i * 100))
    session.commit()
    opts = weekly_checkin(session, 1, WED).options
    assert len(opts) == 6 and len({o.key for o in opts}) == 6
    assert len({o.category for o in opts}) >= 4  # trải đều các nhóm, không chỉ chụp ảnh
    assert opts[0].recommended and not any(o.recommended for o in opts[1:])
    by = {o.key: o for o in opts}
    if "breakfast" in by:  # đang ăn sáng 2/7 -> đề xuất 4/7, lý do nêu đúng số liệu
        assert by["breakfast"].target == 4 and "2/7" in by["breakfast"].reason
    assert all(o.difficulty in {"Dễ", "Vừa", "Thử thách"} and o.reason for o in opts)


def test_steps_goal_needs_health_data_and_uses_personal_threshold(session):
    keys = {o.key for o in weekly_checkin(session, 1, WED).options}
    assert "steps" not in keys and "active_days" not in keys  # chưa kết nối sức khỏe
    with pytest.raises(ValueError):
        set_weekly_goal(session, 1, "steps", WED)
    for i in range(10):
        session.add(DailySteps(user_id=1, day=WED - timedelta(days=i), steps=6000))
    session.commit()
    out = set_weekly_goal(session, 1, "steps", WED)
    assert out.goal.title.startswith("Đi 6.500 bước")  # trung bình 6.000 + 10%, làm tròn 500


def test_midweek_target_never_exceeds_days_left(session):
    saturday = WED + timedelta(days=3)  # còn T7, CN
    out = set_weekly_goal(session, 1, "daily_photo", saturday)
    assert out.goal.target <= 2


def test_new_dishes_and_weigh_in_progress(session):
    session.add(MealChecklistEntry(user_id=1, entry_date=WED - timedelta(days=20), meal_type="lunch", food_id=2, food_name="Rau muống", photo=b"x"))
    session.commit()
    set_weekly_goal(session, 1, "new_dishes", WED)
    for fid in (2, 7, 8):  # món 2 đã từng ăn -> không tính là món mới
        session.add(MealChecklistEntry(user_id=1, entry_date=WED, meal_type="dinner", food_id=fid, food_name=f"m{fid}", photo=b"x"))
    session.commit()
    assert weekly_checkin(session, 1, WED).goal.value == 2
    set_weekly_goal(session, 1, "weigh_in", WED)
    session.add(WeightLog(user_id=1, weight_kg=60, logged_date=WED))
    session.commit()
    assert weekly_checkin(session, 1, WED).goal.value == 1


def test_sunday_plans_next_week_and_rejects_unknown_goal(session):
    out = set_weekly_goal(session, 1, "notes", SUN)
    assert out.starts_tomorrow and out.goal_week_start == date(2026, 12, 7) and out.goal.value == 0
    with pytest.raises(ValueError):
        set_weekly_goal(session, 1, "fly", SUN)
