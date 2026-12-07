"""
src/backend/services/diary_service.py
Checklist món ăn theo thực đơn đã đồng ý.

- Nguồn món của mỗi ngày: thực đơn người dùng đã bấm "Đồng ý" gần nhất có chứa ngày đó.
- Mỗi bữa chụp 1 ảnh chung cho các món đã ăn (save_meal_photo), người dùng nhập số gam từng món;
  mỗi món vẫn là một dòng riêng (ảnh chung, gam/ghi chú riêng) nên calo, ghi chú và thử thách tính như cũ.
- Không nhận diện món ăn từ ảnh: ảnh chỉ là bằng chứng để xem lại quá trình.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import defer
from sqlmodel import Session, col, select

from src.backend.models.schema import (
    VN_TIMEZONE,
    FoodReference,
    Meal,
    MealChecklistEntry,
    MealItem,
    MealPlan,
    get_vn_today,
    utc_now,
)
from src.backend.services.nutrition_service import log_user_meal
from src.backend.services.validators import validate_portion_gram

MEAL_ORDER = ("breakfast", "lunch", "snack", "dinner")
MEAL_LABEL = {"breakfast": "Bữa sáng", "lunch": "Bữa trưa", "snack": "Bữa phụ", "dinner": "Bữa tối"}
MEAL_TYPE_VN = {"breakfast": "Sáng", "lunch": "Trưa", "snack": "Phụ", "dinner": "Tối"}  # loại bữa trong bảng meals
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
    grams: float | None = None  # số gam người dùng nhập
    calories: float | None = None  # = calo/100 g trong food_references × gam / 100 (None nếu chưa nhập gam)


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


def _entry_calories(session: Session | None, e: MealChecklistEntry) -> float | None:
    if session is None or not e.grams:
        return None
    ref = session.get(FoodReference, e.food_id)
    return round(ref.calories_per_100g * e.grams / 100, 1) if ref else None


def _to_out(e: MealChecklistEntry, session: Session | None = None) -> ChecklistEntryOut:
    assert e.id is not None
    return ChecklistEntryOut(
        id=e.id, entry_date=e.entry_date, meal_type=e.meal_type, food_id=e.food_id,
        food_name=e.food_name, note=e.note, created_at=e.created_at,
        grams=e.grams, calories=_entry_calories(session, e),
    )


def _validate_grams(grams: float | None) -> float:
    if grams is None:
        raise ValueError("Vui lòng nhập số gam đã ăn để tính calo.")
    ok, msg = validate_portion_gram(float(grams))
    if not ok:
        raise ValueError(msg)
    return round(float(grams), 1)


def _sync_meal(session: Session, user_id: int, e: MealChecklistEntry) -> None:
    """Ghi (hoặc ghi lại) món đã chụp thành một bữa ăn trong bảng meals, calo tính theo số gam người dùng nhập."""
    if e.meal_id:
        old = session.get(Meal, e.meal_id)
        if old is not None and old.user_id == user_id:
            for it in session.exec(select(MealItem).where(MealItem.meal_id == old.id)).all():
                session.delete(it)
            session.delete(old)
        e.meal_id = None
        session.flush()
    if not e.grams:
        return
    # Bữa ăn thuộc đúng ngày của món đã chụp (giờ Việt Nam hiện tại trong ngày đó)
    logged_at = datetime.combine(e.entry_date, datetime.now(VN_TIMEZONE).timetz())
    res = log_user_meal(session, user_id, MEAL_TYPE_VN[e.meal_type],
                        items=[{"food_id": e.food_id, "estimated_gram": e.grams}], is_confirmed=True, logged_at=logged_at)
    e.meal_id = res.meal_id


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
                calories=it.get("calories"), entry=_to_out(entry, session) if entry else None,
            ))
        # Món đã chụp nhưng không còn trong thực đơn (ví dụ đã đổi món sau khi chụp)
        for e in entries:
            if e.meal_type == mt and (e.id or 0) not in used:
                items.append(ChecklistItemOut(food_id=e.food_id, food_name=e.food_name, in_plan=False, entry=_to_out(e, session)))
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
    session: Session, user_id: int, meal_type: str, food_id: int, photo: bytes, content_type: str, note: str | None = None,
    grams: float | None = None,
) -> ChecklistEntryOut:
    """Chụp ảnh một món trong thực đơn hôm nay -> món đó được tick (chụp lại thì thay ảnh).
    Người dùng nhập số gam đã ăn; calo tính từ food_references và ghi thành bữa ăn (meals) để Tổng quan cộng vào."""
    if meal_type not in MEAL_ORDER:
        raise ValueError("Loại bữa không hợp lệ.")
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Chỉ hỗ trợ ảnh JPEG, PNG hoặc WebP.")
    if not photo:
        raise ValueError("Không nhận được ảnh.")
    if len(photo) > MAX_PHOTO_BYTES:
        raise ValueError("Ảnh quá lớn (tối đa 5MB).")
    clean_note = _clean_note(note)
    clean_grams = _validate_grams(grams)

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
    entry.grams = clean_grams
    session.add(entry)
    session.flush()
    _sync_meal(session, user_id, entry)
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _to_out(entry, session)


class MealPhotoItem(BaseModel):
    food_id: int
    grams: float
    note: str | None = None


MAX_MEAL_ITEMS = 12


def _check_photo(photo: bytes, content_type: str) -> None:
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Chỉ hỗ trợ ảnh JPEG, PNG hoặc WebP.")
    if not photo:
        raise ValueError("Không nhận được ảnh.")
    if len(photo) > MAX_PHOTO_BYTES:
        raise ValueError("Ảnh quá lớn (tối đa 5MB).")


def save_meal_photo(
    session: Session, user_id: int, meal_type: str, photo: bytes, content_type: str, items: list[MealPhotoItem],
) -> list[ChecklistEntryOut]:
    """Chụp 1 ảnh cho cả bữa hôm nay: mọi món đã chọn được tick với ảnh chung, số gam (bắt buộc) và ghi chú riêng.
    Chụp lại thì thay ảnh và số gam của các món được gửi lên; món không gửi giữ nguyên."""
    if meal_type not in MEAL_ORDER:
        raise ValueError("Loại bữa không hợp lệ.")
    _check_photo(photo, content_type)
    if not items:
        raise ValueError("Chọn ít nhất một món đã ăn trong bữa.")
    if len(items) > MAX_MEAL_ITEMS:
        raise ValueError(f"Tối đa {MAX_MEAL_ITEMS} món mỗi bữa.")
    if len({it.food_id for it in items}) != len(items):
        raise ValueError("Mỗi món chỉ được chọn một lần.")

    today = get_vn_today()
    _, plan_day = _plan_days(session, user_id).get(today.isoformat(), (None, None))
    planned = {it["food_id"]: it for it in _planned_items(plan_day)[meal_type]}
    # Kiểm tra hết trước khi ghi để không lưu dở dang một nửa bữa
    cleaned: list[tuple[MealPhotoItem, float, str | None]] = []
    for it in items:
        if it.food_id not in planned:
            raise ValueError(f"Món #{it.food_id} không có trong {MEAL_LABEL[meal_type].lower()} hôm nay.")
        cleaned.append((it, _validate_grams(it.grams), _clean_note(it.note)))

    existing = {
        e.food_id: e
        for e in session.exec(
            select(MealChecklistEntry).options(defer(MealChecklistEntry.photo)).where(
                MealChecklistEntry.user_id == user_id,
                MealChecklistEntry.entry_date == today,
                MealChecklistEntry.meal_type == meal_type,
            )
        ).all()
    }
    now = utc_now()
    saved: list[MealChecklistEntry] = []
    for it, grams, note in cleaned:
        entry = existing.get(it.food_id)
        if entry is None:
            entry = MealChecklistEntry(user_id=user_id, entry_date=today, meal_type=meal_type, food_id=it.food_id,
                                       food_name=planned[it.food_id]["food_name"], photo=photo, photo_content_type=content_type)
        else:
            entry.photo, entry.photo_content_type = photo, content_type
        entry.created_at, entry.note, entry.grams = now, note, grams
        session.add(entry)
        session.flush()
        _sync_meal(session, user_id, entry)
        session.add(entry)
        saved.append(entry)
    session.commit()
    for e in saved:
        session.refresh(e)
    return [_to_out(e, session) for e in saved]


def get_entry(session: Session, user_id: int, entry_id: int) -> MealChecklistEntry | None:
    entry = session.get(MealChecklistEntry, entry_id)
    if entry is None or entry.user_id != user_id:
        return None
    return entry


_UNSET = object()


def update_note(session: Session, user_id: int, entry_id: int, note: str | None | object = _UNSET,
                grams: float | None = None) -> ChecklistEntryOut | None:
    """Sửa ghi chú và/hoặc số gam của món đã tick (đổi gam thì tính lại calo của bữa ăn tương ứng)."""
    entry = get_entry(session, user_id, entry_id)
    if entry is None:
        return None
    if note is not _UNSET:
        entry.note = _clean_note(note)  # type: ignore[arg-type]
    if grams is not None:
        entry.grams = _validate_grams(grams)
        _sync_meal(session, user_id, entry)
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _to_out(entry, session)


def delete_today_entry(session: Session, user_id: int, entry_id: int) -> bool:
    """Bỏ tick: chỉ xóa được ảnh của hôm nay để nhật ký các ngày trước giữ nguyên."""
    entry = get_entry(session, user_id, entry_id)
    if entry is None:
        return False
    if entry.entry_date != get_vn_today():
        raise ValueError("Chỉ có thể bỏ tick món của ngày hôm nay.")
    entry.grams = None
    _sync_meal(session, user_id, entry)  # bỏ tick thì xóa luôn calo đã cộng
    session.delete(entry)
    session.commit()
    return True
