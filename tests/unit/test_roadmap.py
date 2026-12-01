"""Kiểm thử lộ trình: dự báo theo dữ liệu thật, calo thích ứng chỉ khi đủ dữ liệu, ngân sách calo tuần."""
from datetime import UTC, date, datetime, time, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import VN_TIMEZONE, FoodReference, Goal, Meal, MealItem, User, WeightLog
from src.backend.services.roadmap_service import apply_adjustment, build_roadmap

TODAY = date(2026, 12, 2)  # thứ Tư
START = TODAY - timedelta(days=28)


@pytest.fixture()
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=1, username="u1", email="u1@example.com", password_hash="x"))
        s.add(FoodReference(id=1, food_name="Cơm", calories_per_100g=100, protein_per_100g=2, carbs_per_100g=28, fat_per_100g=0.3))
        s.add(Goal(user_id=1, gender="female", current_weight_kg=70, target_weight=64, goal_type="lose_weight", weekly_pace_kg=0.5,
                   tdee_calories=2000, target_calories=1450, updated_at=datetime.combine(START, time(9), tzinfo=UTC)))
        s.commit()
        yield s


def _eat(s, d, kcal):
    m = Meal(user_id=1, meal_type="Trưa", logged_at=datetime.combine(d, time(12), tzinfo=VN_TIMEZONE))
    s.add(m)
    s.flush()
    s.add(MealItem(meal_id=m.id, food_id=1, estimated_gram=kcal, estimated_calories=kcal))


def _weigh(s, d, w):
    s.add(WeightLog(user_id=1, weight_kg=w, logged_date=d))


def test_plan_without_weights_shows_planned_date_only(session):
    r = build_roadmap(session, 1, TODAY)
    assert r.status == "need_weight" and r.planned_end_date == START + timedelta(days=84)  # 6 kg / 0.5 kg/tuần = 12 tuần
    assert [m.weight for m in r.milestones] == [69, 68, 67, 66, 65, 64]
    assert r.adjustment.status == "not_enough_data" and "cần" in r.adjustment.message


def test_ahead_of_plan_and_projection_from_actual_weights(session):
    for i, w in enumerate([70, 69.4, 68.9, 68.2, 67.6]):  # ~0.6 kg/tuần
        _weigh(session, START + timedelta(days=7 * i), w)
    session.commit()
    r = build_roadmap(session, 1, TODAY)
    assert r.current_weight == 67.6 and r.remaining_kg == 3.6
    assert r.status == "ahead" and r.days_ahead > 0  # lẽ ra 68.0 kg sau 4 tuần
    assert r.actual_rate_kg_week < 0 and r.projected_end_date > TODAY
    assert r.milestones[0].reached_date == START + timedelta(days=14)  # 68,9 kg ở tuần 2 mới chạm mốc 69 kg


def test_adaptive_suggests_only_with_enough_data_and_caps_step(session):
    # 21 ngày: ăn 1450 kcal/ngày nhưng cân không giảm -> TDEE thật ~1450 -> đề xuất giảm, tối đa 200 kcal, không dưới 1200
    for i in range(1, 22):
        _eat(session, TODAY - timedelta(days=i), 1450)
    for i in (20, 13, 6, 1):
        _weigh(session, TODAY - timedelta(days=i), 70)
    session.commit()
    adj = build_roadmap(session, 1, TODAY).adjustment
    assert adj.status == "suggest" and adj.estimated_tdee == 1450
    assert adj.suggested_target == 1250  # 1450 - 200 (bước tối đa)
    r = apply_adjustment(session, 1, TODAY)
    goal = session.get(Goal, 1)
    assert goal.target_calories == 1250 and goal.target_protein_g == round(1250 * 0.30 / 4, 1)
    assert r.start_date == START and r.start_weight == 70  # mốc lộ trình giữ nguyên
    with pytest.raises(ValueError):
        apply_adjustment(session, 1, TODAY)  # đề xuất kế tiếp đã chạm ngưỡng an toàn 1200 -> không còn đề xuất


def test_weekly_budget_spreads_overeating_with_safety_floor(session):
    monday = TODAY - timedelta(days=2)
    _eat(session, monday, 2500)  # vượt 1050 kcal
    _eat(session, monday + timedelta(days=1), 1450)
    session.commit()
    wk = build_roadmap(session, 1, TODAY).week
    assert wk.budget == 1450 * 7 and wk.consumed == 3950 and wk.days_left == 5
    assert wk.today_allowance == 1240  # (10150 - 3950) / 5
    assert [d.is_today for d in wk.days].index(True) == 2
    _eat(session, monday, 3000)  # ăn quá nhiều -> không gợi ý dưới ngưỡng sàn
    session.commit()
    assert build_roadmap(session, 1, TODAY).week.today_allowance == 1200


def test_no_goal(session):
    session.delete(session.get(Goal, 1))
    session.commit()
    assert build_roadmap(session, 1, TODAY).has_goal is False


def test_weekly_budget_treats_unlogged_past_days_as_unknown_not_zero(session):
    # Thứ Hai, thứ Ba chưa ghi gì: không được khuyên hôm nay ăn bù nhiều hơn hạn mức
    wk = build_roadmap(session, 1, TODAY).week
    assert wk.unlogged_days == 2 and wk.today_allowance == 1450


def test_weekly_budget_never_suggests_more_than_daily_target(session):
    _eat(session, TODAY - timedelta(days=2), 360)  # thứ Hai ghi ít (có thể ghi thiếu bữa)
    session.commit()
    assert build_roadmap(session, 1, TODAY).week.today_allowance == 1450
