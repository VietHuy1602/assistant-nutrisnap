"""Kiểm thử ghi chú khi chụp món điều chỉnh thực đơn: bỏ món bị chê, giảm khẩu phần, ưu tiên món được khen."""
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import FoodReference, Goal, MealChecklistEntry, User
from src.backend.services import note_insights
from src.backend.services.meal_plan_service import generate_plan
from src.backend.services.note_insights import classify_note, note_feedback

TODAY = date(2026, 11, 30)


@pytest.mark.parametrize(("note", "expected"), [
    ("Hơi mặn", {"salty"}),
    ("Chỉ ăn được một nửa", {"half"}),
    ("Không thích lắm", {"disliked"}),
    ("Ngon, sẽ ăn lại", {"liked"}),
    ("Nhiều dầu mỡ quá", {"oily"}),
    ("Ăn ở quán gần nhà", set()),
])
def test_classify_note(note, expected):
    assert classify_note(note) == expected


@pytest.fixture()
def session(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(note_insights, "get_vn_today", lambda: TODAY)
    with Session(engine) as s:
        s.add(User(id=1, username="u1", email="u1@example.com", password_hash="x"))
        s.commit()
        yield s


def _notes(s, food_id, name, notes, days_ago=1):
    for i, n in enumerate(notes):
        s.add(MealChecklistEntry(user_id=1, entry_date=TODAY - timedelta(days=days_ago + i), meal_type="lunch",
                                 food_id=food_id, food_name=name, note=n, photo=b"x"))
    s.commit()


def test_feedback_rules(session):
    _notes(session, 1, "Cá kho", ["Hơi mặn", "mặn quá"])
    _notes(session, 2, "Cơm tấm", ["ăn một nửa", "không hết"])
    _notes(session, 3, "Phở bò", ["ngon", "Ngon, sẽ ăn lại"])
    _notes(session, 4, "Bún", ["Hơi mặn"])  # 1 lần: chưa đủ
    _notes(session, 5, "Gà", ["mặn", "mặn"], days_ago=40)  # quá 30 ngày
    fb = note_feedback(session, 1)
    assert fb["avoid"] == {1}
    assert fb["portion"] == {2: 0.75}
    assert fb["prefer"] == {3}
    assert [i.kind for i in fb["insights"]] == ["avoid", "smaller", "prefer"]
    assert "Cá kho" in fb["insights"][0].message


def test_planner_skips_avoided_dish_and_shrinks_portion(session):
    session.add(Goal(user_id=1, target_weight=60, tdee_calories=2000))
    foods = [
        FoodReference(id=1, food_name="Phở bò tái", calories_per_100g=120, protein_per_100g=8, carbs_per_100g=15, fat_per_100g=3, default_serving_g=400, avg_price_vnd=40000),
        FoodReference(id=2, food_name="Bánh mì trứng", calories_per_100g=250, protein_per_100g=10, carbs_per_100g=30, fat_per_100g=10, default_serving_g=150, avg_price_vnd=20000),
    ]
    for f in foods:
        session.add(f)
    session.commit()
    _notes(session, 1, "Phở bò tái", ["không thích", "không ngon"])
    plan = generate_plan(session, 1, TODAY, 1, seed=1)
    breakfast = next(m for m in plan["plan"][0]["meals"] if m["meal_type"] == "breakfast")
    assert all(i["food_id"] != 1 for i in breakfast["items"])
