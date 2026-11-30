"""Kiểm thử "Nhìn lại tuần": đếm món đã tick, món được ghi chú thích nhất, cân nặng thay đổi."""
from datetime import date, timedelta

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import MealChecklistEntry, User, WeightLog
from src.backend.services.recap_service import is_positive, weekly_recap

END = date(2026, 11, 30)


def test_is_positive_handles_accents_and_negation():
    assert is_positive("Ngon, sẽ ăn lại")
    assert is_positive("vừa miệng")
    assert not is_positive("Không ngon lắm")
    assert not is_positive("Hơi mặn")
    assert not is_positive(None)


def test_weekly_recap_summarises_only_this_users_week():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        for uid in (1, 2):
            s.add(User(id=uid, username=f"u{uid}", email=f"u{uid}@example.com", password_hash="x"))
        rows = [
            (1, END, "Phở bò", "Ngon quá"), (1, END - timedelta(days=1), "Phở bò", "ngon"),
            (1, END - timedelta(days=2), "Cá kho", "Hơi mặn"), (1, END - timedelta(days=9), "Bún", "ngon"),
            (2, END, "Gà luộc", "ngon"),
        ]
        for i, (uid, d, name, note) in enumerate(rows):
            s.add(MealChecklistEntry(user_id=uid, entry_date=d, meal_type="lunch", food_id=i + 1, food_name=name, note=note, photo=b"x"))
        s.add(WeightLog(user_id=1, weight_kg=72.0, logged_date=END - timedelta(days=6)))
        s.add(WeightLog(user_id=1, weight_kg=71.4, logged_date=END))
        s.commit()

        recap = weekly_recap(s, 1, END)
    assert (recap.start, recap.end) == (END - timedelta(days=6), END)
    assert (recap.days_with_ticks, recap.dishes_ticked, recap.notes_count) == (3, 3, 3)
    assert (recap.favorite_dish, recap.favorite_count) == ("Phở bò", 2)
    assert recap.weight_change == -0.6
    assert {p.food_name for p in recap.photos} == {"Phở bò", "Cá kho"}
