"""Kiểm thử checklist món ăn theo thực đơn đã đồng ý: chụp từng món để tick, ghi chú, cô lập dữ liệu."""
import json
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import MealChecklistEntry, MealPlan, User
from src.backend.services import diary_service
from src.backend.services.diary_service import (
    delete_today_entry,
    get_day,
    get_entry,
    get_month,
    save_today_photo,
    update_note,
)

TODAY = date(2026, 11, 30)


def _plan(start: date, days: int, dishes: dict[str, list[tuple[int, str]]]) -> str:
    return json.dumps({"start_date": start.isoformat(), "plan": [
        {"date": (start + timedelta(days=i)).isoformat(), "meals": [
            {"meal_type": mt, "label": mt, "items": [{"food_id": fid, "food_name": n, "grams": 100, "calories": 200} for fid, n in items]}
            for mt, items in dishes.items()
        ]} for i in range(days)
    ]}, ensure_ascii=False)


@pytest.fixture()
def session(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(diary_service, "get_vn_today", lambda: TODAY)
    with Session(engine) as s:
        for uid in (1, 2):
            s.add(User(id=uid, username=f"u{uid}", email=f"u{uid}@example.com", password_hash="x"))
        s.add(MealPlan(user_id=1, start_date=(TODAY - timedelta(days=1)).isoformat(), days=2,
                       plan_json=_plan(TODAY - timedelta(days=1), 2, {"breakfast": [(10, "Phở bò")], "lunch": [(20, "Cơm trắng"), (21, "Cá kho")]})))
        s.commit()
        yield s


def test_day_lists_planned_dishes_unticked(session):
    day = get_day(session, 1, TODAY)
    assert day.has_plan and (day.done, day.total) == (0, 3)
    assert [i.food_name for m in day.meals for i in m.items] == ["Phở bò", "Cơm trắng", "Cá kho"]


def test_photo_with_note_ticks_dish_and_retake_replaces(session):
    first = save_today_photo(session, 1, "lunch", 21, b"a", "image/jpeg", "  Hơi mặn  ")
    second = save_today_photo(session, 1, "lunch", 21, b"b", "image/png", "Ngon")
    assert first.id == second.id and second.note == "Ngon"
    day = get_day(session, 1, TODAY)
    assert (day.done, day.total) == (1, 3)
    assert get_entry(session, 1, second.id).photo == b"b"


def test_rejects_dish_not_in_today_plan_and_bad_input(session):
    with pytest.raises(ValueError, match="không có trong thực đơn"):
        save_today_photo(session, 1, "dinner", 10, b"a", "image/jpeg")
    with pytest.raises(ValueError, match="không có trong thực đơn"):
        save_today_photo(session, 2, "breakfast", 10, b"a", "image/jpeg")
    with pytest.raises(ValueError):
        save_today_photo(session, 1, "breakfast", 10, b"a", "text/plain")
    with pytest.raises(ValueError):
        save_today_photo(session, 1, "breakfast", 10, b"a", "image/jpeg", "x" * 501)


def test_note_edit_and_isolation(session):
    entry = save_today_photo(session, 1, "breakfast", 10, b"a", "image/jpeg")
    assert update_note(session, 1, entry.id, "Ăn hết").note == "Ăn hết"
    assert update_note(session, 2, entry.id, "hack") is None
    assert get_entry(session, 2, entry.id) is None
    assert delete_today_entry(session, 2, entry.id) is False
    assert get_day(session, 2, TODAY).has_plan is False


def test_cannot_untick_past_day_and_month_counts(session):
    yesterday = TODAY - timedelta(days=1)
    session.add(MealChecklistEntry(user_id=1, entry_date=yesterday, meal_type="breakfast", food_id=10, food_name="Phở bò", photo=b"x"))
    session.commit()
    past = get_day(session, 1, yesterday).meals[0].items[0].entry
    with pytest.raises(ValueError):
        delete_today_entry(session, 1, past.id)
    month = get_month(session, 1, 2026, 11)
    assert [(d.date, d.done, d.total) for d in month.days] == [(yesterday, 1, 3), (TODAY, 0, 3)]


def test_newer_accepted_plan_overrides_and_keeps_old_photo_as_extra(session):
    save_today_photo(session, 1, "breakfast", 10, b"a", "image/jpeg")
    session.add(MealPlan(user_id=1, start_date=TODAY.isoformat(), days=1, plan_json=_plan(TODAY, 1, {"breakfast": [(11, "Bún bò")]})))
    session.commit()
    day = get_day(session, 1, TODAY)
    items = day.meals[0].items
    assert [(i.food_name, i.in_plan, i.entry is not None) for i in items] == [("Bún bò", True, False), ("Phở bò", False, True)]
    assert (day.done, day.total) == (0, 1)
