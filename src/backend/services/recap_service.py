"""
src/backend/services/recap_service.py
"Nhìn lại tuần": tổng kết 7 ngày từ chính ảnh món ăn, ghi chú, calo và cân nặng của người dùng.
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta

from pydantic import BaseModel
from sqlalchemy.orm import defer
from sqlmodel import Session, select

from src.backend.models.schema import Meal, MealChecklistEntry, MealItem, WeightLog
from src.backend.services.diary_service import _plan_days, _planned_items

POSITIVE_WORDS = ("ngon", "thich", "vua mieng", "se an lai", "tuyet", "hop khau vi", "no lau")
MAX_PHOTOS = 12


def norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def is_positive(note: str | None) -> bool:
    n = norm(note or "")
    if not n or "khong" in n.split():
        return False
    return any(w in n for w in POSITIVE_WORDS)


class RecapPhoto(BaseModel):
    entry_id: int
    food_name: str
    entry_date: date
    note: str | None


class WeeklyRecapOut(BaseModel):
    start: date
    end: date
    days_with_ticks: int
    dishes_ticked: int
    dishes_planned: int
    avg_calories: float | None
    weight_start: float | None
    weight_end: float | None
    weight_change: float | None
    favorite_dish: str | None
    favorite_count: int
    notes_count: int
    photos: list[RecapPhoto]
    highlight_notes: list[RecapPhoto]


def weekly_recap(session: Session, user_id: int, end: date) -> WeeklyRecapOut:
    start = end - timedelta(days=6)
    entries = list(session.exec(
        select(MealChecklistEntry).options(defer(MealChecklistEntry.photo))
        .where(MealChecklistEntry.user_id == user_id, MealChecklistEntry.entry_date >= start, MealChecklistEntry.entry_date <= end)
        .order_by(MealChecklistEntry.entry_date, MealChecklistEntry.created_at)
    ).all())

    # Tổng số món theo thực đơn trong 7 ngày (đọc danh sách thực đơn một lần)
    plan_map = _plan_days(session, user_id)
    planned = 0
    for i in range(7):
        _, day = plan_map.get((start + timedelta(days=i)).isoformat(), (None, None))
        planned += sum(len(v) for v in _planned_items(day).values())

    # Calo trung bình trên các ngày có ghi bữa: một truy vấn gộp (tránh N+1 khi CSDL ở xa)
    rows = session.exec(
        select(Meal.logged_at, MealItem.estimated_calories)
        .join(MealItem, MealItem.meal_id == Meal.id)
        .where(
            Meal.user_id == user_id,
            Meal.logged_at >= datetime.combine(start - timedelta(days=1), time(17), tzinfo=UTC),
            Meal.logged_at < datetime.combine(end, time(17), tzinfo=UTC),
        )
    ).all()
    per_day: dict[date, float] = {}
    for logged_at, kcal in rows:
        local_day = (logged_at.replace(tzinfo=logged_at.tzinfo or UTC) + timedelta(hours=7)).date()
        if start <= local_day <= end:
            per_day[local_day] = per_day.get(local_day, 0.0) + (kcal or 0.0)
    avg = round(sum(per_day.values()) / len(per_day)) if per_day else None

    weights = session.exec(
        select(WeightLog).where(WeightLog.user_id == user_id, WeightLog.logged_date >= start, WeightLog.logged_date <= end)
        .order_by(WeightLog.logged_date)
    ).all()
    w_start = weights[0].weight_kg if weights else None
    w_end = weights[-1].weight_kg if weights else None

    liked = Counter(e.food_name for e in entries if is_positive(e.note))
    fav, fav_count = (liked.most_common(1)[0] if liked else (None, 0))
    noted = [e for e in entries if e.note]

    # Ảnh ghép: rải đều theo ngày, ưu tiên món có ghi chú tích cực
    ranked = sorted(entries, key=lambda e: (not is_positive(e.note), e.entry_date, e.created_at))
    seen_days: Counter[date] = Counter()
    photos: list[MealChecklistEntry] = []
    for e in ranked:
        if len(photos) >= MAX_PHOTOS:
            break
        if seen_days[e.entry_date] < 2:
            photos.append(e)
            seen_days[e.entry_date] += 1
    for e in ranked:
        if len(photos) >= MAX_PHOTOS:
            break
        if e not in photos:
            photos.append(e)
    photos.sort(key=lambda e: (e.entry_date, e.created_at))

    to_photo = lambda e: RecapPhoto(entry_id=e.id or 0, food_name=e.food_name, entry_date=e.entry_date, note=e.note)  # noqa: E731
    return WeeklyRecapOut(
        start=start,
        end=end,
        days_with_ticks=len({e.entry_date for e in entries}),
        dishes_ticked=len(entries),
        dishes_planned=planned,
        avg_calories=avg,
        weight_start=w_start,
        weight_end=w_end,
        weight_change=round(w_end - w_start, 1) if w_start is not None and w_end is not None else None,
        favorite_dish=fav,
        favorite_count=fav_count,
        notes_count=len(noted),
        photos=[to_photo(e) for e in photos],
        highlight_notes=[to_photo(e) for e in sorted(noted, key=lambda e: not is_positive(e.note))[:3]],
    )
