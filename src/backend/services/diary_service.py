"""
src/backend/services/diary_service.py
Checklist món ăn theo thực đơn đã đồng ý.

- Nguồn món của mỗi ngày: thực đơn người dùng đã bấm "Đồng ý" gần nhất có chứa ngày đó.
- Mỗi món được tick khi người dùng chụp ảnh món đó (kèm ghi chú tùy chọn).
- Không nhận diện món ăn từ ảnh: ảnh chỉ là bằng chứng để xem lại quá trình.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import defer
from sqlmodel import Session, col, select

from src.backend.models.schema import MealChecklistEntry, MealPlan, get_vn_today, utc_now

MEAL_ORDER = ("breakfast", "lunch", "snack", "dinner")
MEAL_LABEL = {"breakfast": "Bữa sáng", "lunch": "Bữa trưa", "snack": "Bữa phụ", "dinner": "Bữa tối"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_NOTE_CHARS = 500


class ChecklistEntryOut(BaseModel):
    id: int
    entry_date: date
    meal_type: str
    food_id: int
    food_name: str
    note: str | None
    created_at: datetime


class ChecklistItemOut(BaseModel):
    food_id: int
    food_name: str
    grams: float | None = None
    calories: float | None = None
    in_plan: bool = True
    entry: ChecklistEntryOut | None = None


class ChecklistMealOut(BaseModel):
    meal_type: str
    label: str
    items: list[ChecklistItemOut]


class ChecklistDayOut(BaseModel):
    date: date
    today: date
    has_plan: bool
    plan_id: int | None
    meals: list[ChecklistMealOut]
    done: int
    total: int


class ChecklistDaySummary(BaseModel):
    date: date
    done: int
    total: int


class ChecklistMonthOut(BaseModel):
    month: str  # YYYY-MM
    today: date
    days: list[ChecklistDaySummary]


def _to_out(e: MealChecklistEntry) -> ChecklistEntryOut:
    assert e.id is not None
    return ChecklistEntryOut(
        id=e.id, entry_date=e.entry_date, meal_type=e.meal_type, food_id=e.food_id,
        food_name=e.food_name, note=e.note, created_at=e.created_at,
    )


def _clean_note(note: str | None) -> str | None:
    if note is None:
        return None
    note = note.strip()
    if len(note) > MAX_NOTE_CHARS:
        raise ValueError(f"Ghi chú tối đa {MAX_NOTE_CHARS} ký tự.")
    return note or None


def _plan_days(session: Session, user_id: int) -> dict[str, tuple[int, dict[str, Any]]]:
    """Ngày (YYYY-MM-DD) -> (plan_id, ngày trong thực đơn). Thực đơn đồng ý sau ghi đè thực đơn trước."""
    rows = session.exec(
        # Chỉ thực đơn người dùng đã đồng ý (bỏ các gợi ý "suggested" chưa xác nhận)
        select(MealPlan).where(MealPlan.user_id == user_id, MealPlan.status == "accepted").order_by(col(MealPlan.id))
    ).all()
    out: dict[str, tuple[int, dict[str, Any]]] = {}
    for row in rows:
        try:
            plan = json.loads(row.plan_json)
        except (TypeError, ValueError):
            continue
        for day in plan.get("plan") or []:
            if isinstance(day, dict) and isinstance(day.get("date"), str):
                out[day["date"]] = (row.id or 0, day)
    return out


def _planned_items(day: dict[str, Any] | None) -> dict[str, list[dict[str, Any]]]:
    by_meal: dict[str, list[dict[str, Any]]] = {m: [] for m in MEAL_ORDER}
    for meal in (day or {}).get("meals") or []:
        mt = meal.get("meal_type")
        if mt not in by_meal:
            continue
        for item in meal.get("items") or []:
            if isinstance(item.get("food_id"), int) and item.get("food_name"):
                by_meal[mt].append(item)
    return by_meal


def _entries_between(session: Session, user_id: int, start: date, end: date) -> list[MealChecklistEntry]:
    return list(session.exec(
        select(MealChecklistEntry).options(defer(MealChecklistEntry.photo))
        .where(
            MealChecklistEntry.user_id == user_id,
            MealChecklistEntry.entry_date >= start,
            MealChecklistEntry.entry_date <= end,
        )
        .order_by(MealChecklistEntry.created_at)
    ).all())


def get_day(session: Session, user_id: int, d: date) -> ChecklistDayOut:
    plan_map = _plan_days(session, user_id)
    plan_id, plan_day = plan_map.get(d.isoformat(), (None, None))
    planned = _planned_items(plan_day)
    entries = _entries_between(session, user_id, d, d)
    used: set[int] = set()

    meals: list[ChecklistMealOut] = []
    for mt in MEAL_ORDER:
        items: list[ChecklistItemOut] = []
        for it in planned[mt]:
            entry = next((e for e in entries if e.meal_type == mt and e.food_id == it["food_id"]), None)
            if entry is not None:
                used.add(entry.id or 0)
            items.append(ChecklistItemOut(
                food_id=it["food_id"], food_name=it["food_name"], grams=it.get("grams"),
                calories=it.get("calories"), entry=_to_out(entry) if entry else None,
            ))
        # Món đã chụp nhưng không còn trong thực đơn (ví dụ đã đổi món sau khi chụp)
        for e in entries:
            if e.meal_type == mt and (e.id or 0) not in used:
                items.append(ChecklistItemOut(food_id=e.food_id, food_name=e.food_name, in_plan=False, entry=_to_out(e)))
        if items:
            meals.append(ChecklistMealOut(meal_type=mt, label=MEAL_LABEL[mt], items=items))

    total = sum(len(planned[mt]) for mt in MEAL_ORDER)
    done = sum(1 for m in meals for i in m.items if i.in_plan and i.entry)
    return ChecklistDayOut(
        date=d, today=get_vn_today(), has_plan=plan_day is not None, plan_id=plan_id,
        meals=meals, done=done, total=total,
    )


def get_month(session: Session, user_id: int, year: int, month: int) -> ChecklistMonthOut:
    first = date(year, month, 1)
    last = (date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)) - timedelta(days=1)
    plan_map = _plan_days(session, user_id)
    entries = _entries_between(session, user_id, first, last)
    keys: dict[date, tuple[int, int]] = {}
    for key, (_, day) in plan_map.items():
        d = date.fromisoformat(key)
        if first <= d <= last:
            planned = _planned_items(day)
            pairs = {(mt, it["food_id"]) for mt in MEAL_ORDER for it in planned[mt]}
            done = len({(e.meal_type, e.food_id) for e in entries if e.entry_date == d} & pairs)
            keys[d] = (done, len(pairs))
    for e in entries:
        keys.setdefault(e.entry_date, (0, 0))
    return ChecklistMonthOut(
        month=f"{year:04d}-{month:02d}",
        today=get_vn_today(),
        days=[ChecklistDaySummary(date=d, done=v[0], total=v[1]) for d, v in sorted(keys.items())],
    )


def save_today_photo(
    session: Session, user_id: int, meal_type: str, food_id: int, photo: bytes, content_type: str, note: str | None = None
) -> ChecklistEntryOut:
    """Chụp ảnh một món trong thực đơn hôm nay -> món đó được tick (chụp lại thì thay ảnh)."""
    if meal_type not in MEAL_ORDER:
        raise ValueError("Loại bữa không hợp lệ.")
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Chỉ hỗ trợ ảnh JPEG, PNG hoặc WebP.")
    if not photo:
        raise ValueError("Không nhận được ảnh.")
    if len(photo) > MAX_PHOTO_BYTES:
        raise ValueError("Ảnh quá lớn (tối đa 5MB).")
    clean_note = _clean_note(note)

    today = get_vn_today()
    _, plan_day = _plan_days(session, user_id).get(today.isoformat(), (None, None))
    item = next((it for it in _planned_items(plan_day)[meal_type] if it["food_id"] == food_id), None)
    if item is None:
        raise ValueError("Món này không có trong thực đơn hôm nay.")

    entry = session.exec(
        select(MealChecklistEntry).options(defer(MealChecklistEntry.photo)).where(
            MealChecklistEntry.user_id == user_id,
            MealChecklistEntry.entry_date == today,
            MealChecklistEntry.meal_type == meal_type,
            MealChecklistEntry.food_id == food_id,
        )
    ).first()
    if entry is None:
        entry = MealChecklistEntry(user_id=user_id, entry_date=today, meal_type=meal_type, food_id=food_id,
                                   food_name=item["food_name"], photo=photo, photo_content_type=content_type)
    else:
        entry.photo, entry.photo_content_type, entry.created_at = photo, content_type, utc_now()
    entry.note = clean_note
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _to_out(entry)


def get_entry(session: Session, user_id: int, entry_id: int) -> MealChecklistEntry | None:
    entry = session.get(MealChecklistEntry, entry_id)
    if entry is None or entry.user_id != user_id:
        return None
    return entry


def update_note(session: Session, user_id: int, entry_id: int, note: str | None) -> ChecklistEntryOut | None:
    entry = get_entry(session, user_id, entry_id)
    if entry is None:
        return None
    entry.note = _clean_note(note)
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _to_out(entry)


def delete_today_entry(session: Session, user_id: int, entry_id: int) -> bool:
    """Bỏ tick: chỉ xóa được ảnh của hôm nay để nhật ký các ngày trước giữ nguyên."""
    entry = get_entry(session, user_id, entry_id)
    if entry is None:
        return False
    if entry.entry_date != get_vn_today():
        raise ValueError("Chỉ có thể bỏ tick món của ngày hôm nay.")
    session.delete(entry)
    session.commit()
    return True
