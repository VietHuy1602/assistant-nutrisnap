"""Kiểm thử gợi ý thực đơn ngày mai (20h) và danh sách đi chợ cho món chưa tick (6h)."""
import json
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from src.backend.models.schema import FoodRecipe, FoodReference, Goal, MealChecklistEntry, MealPlan, User
from src.backend.services import diary_service, plan_reminder_service
from src.backend.services.plan_reminder_service import (
    accept_tomorrow,
    drop_covered_suggestions,
    get_shopping_list,
    get_tomorrow,
)

TODAY = date(2026, 11, 30)
TOMORROW = TODAY + timedelta(days=1)


def _plan(start: date, days: int) -> str:
    return json.dumps({"start_date": start.isoformat(), "plan": [
        {"date": (start + timedelta(days=i)).isoformat(), "meals": [
            {"meal_type": "breakfast", "label": "Bữa sáng", "items": [{"food_id": 1, "food_name": "Phở bò tái", "grams": 350, "role": "main"}]},
            {"meal_type": "lunch", "label": "Bữa trưa", "items": [{"food_id": 2, "food_name": "Thịt kho", "grams": 150, "role": "protein"},
                                                                  {"food_id": 3, "food_name": "Canh chua", "grams": 200, "role": "soup"}]},
        ]} for i in range(days)
    ]}, ensure_ascii=False)


@pytest.fixture()
def session(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    for mod in (plan_reminder_service, diary_service):
        monkeypatch.setattr(mod, "get_vn_today", lambda: TODAY)
    with Session(engine) as s:
        s.add(User(id=1, username="u1", email="u1@example.com", password_hash="x"))
        s.add(Goal(user_id=1, target_weight=60, tdee_calories=2000))
        for fid, name, kcal in [(1, "Phở bò tái", 120), (2, "Thịt kho", 250), (3, "Canh chua", 40), (4, "Bánh mì trứng", 250),
                                (5, "Cơm trắng", 130), (6, "Rau muống xào", 60), (7, "Cá kho tộ", 180), (8, "Sữa chua", 90)]:
            s.add(FoodReference(id=fid, food_name=name, calories_per_100g=kcal, protein_per_100g=8, carbs_per_100g=15,
                                fat_per_100g=4, default_serving_g=250, avg_price_vnd=30000))
        s.commit()
        yield s


def test_tomorrow_suggestion_is_stable_then_accepted(session):
    first = get_tomorrow(session, 1)
    assert not first.covered and first.plan and first.plan["plan"][0]["date"] == TOMORROW.isoformat()
    again = get_tomorrow(session, 1)
    assert again.suggestion_id == first.suggestion_id  # cùng một gợi ý cho thông báo và thẻ trên app
    # Gợi ý chưa đồng ý không được tính là thực đơn (không vào checklist)
    assert diary_service.get_day(session, 1, TOMORROW).has_plan is False

    accepted = accept_tomorrow(session, 1)
    assert accepted.covered and TOMORROW in accepted.covered_dates
    assert diary_service.get_day(session, 1, TOMORROW).has_plan is True


def test_no_suggestion_when_week_plan_covers_tomorrow(session):
    session.add(MealPlan(user_id=1, start_date=TODAY.isoformat(), days=7, plan_json=_plan(TODAY, 7)))
    session.commit()
    out = get_tomorrow(session, 1)
    assert out.covered and out.plan is None and out.suggestion_id is None
    assert session.exec(select(MealPlan).where(MealPlan.status == "suggested")).all() == []


def test_regenerate_and_drop_covered_suggestions(session):
    a = get_tomorrow(session, 1)
    b = get_tomorrow(session, 1, regenerate=True)
    assert b.suggestion_id != a.suggestion_id
    session.add(MealPlan(user_id=1, start_date=TOMORROW.isoformat(), days=1, plan_json=_plan(TOMORROW, 1)))
    session.commit()
    drop_covered_suggestions(session, 1)
    assert session.exec(select(MealPlan).where(MealPlan.status == "suggested")).all() == []


def test_shopping_list_covers_only_unticked_dishes_and_merges_ingredients(session):
    session.add(MealPlan(user_id=1, start_date=TODAY.isoformat(), days=1, plan_json=_plan(TODAY, 1)))
    session.add(FoodRecipe(food_id=2, recipe_json=json.dumps({"ingredients": [{"name": "Thịt ba chỉ", "amount": "200 g"}, {"name": "Nước mắm", "amount": "2 muỗng"}]})))
    session.add(FoodRecipe(food_id=3, recipe_json=json.dumps({"ingredients": [{"name": "nước mắm", "amount": "1 muỗng"}, {"name": "Cá lóc", "amount": "300 g"}]})))
    session.add(MealChecklistEntry(user_id=1, entry_date=TODAY, meal_type="breakfast", food_id=1, food_name="Phở bò tái", photo=b"x"))
    session.commit()

    out = get_shopping_list(session, 1)
    assert out.has_plan
    assert [d.food_name for d in out.dishes] == ["Thịt kho", "Canh chua"]  # phở đã tick -> không cần mua
    assert out.missing_recipes == 0
    sauce = next(i for i in out.ingredients if i.key == "nuoc mam")
    assert sauce.amounts == ["2 muỗng (Thịt kho)", "1 muỗng (Canh chua)"]
    assert sauce.dishes == ["Thịt kho", "Canh chua"]


def test_shopping_list_flags_dishes_without_recipe(session):
    session.add(MealPlan(user_id=1, start_date=TODAY.isoformat(), days=1, plan_json=_plan(TODAY, 1)))
    session.commit()
    out = get_shopping_list(session, 1)
    assert out.missing_recipes == 3 and out.ingredients == []
    assert get_shopping_list(session, 1, TODAY + timedelta(days=5)).has_plan is False
