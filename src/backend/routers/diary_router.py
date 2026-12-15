"""
src/backend/routers/diary_router.py
Checklist món ăn theo thực đơn đã đồng ý: chụp ảnh từng món (kèm ghi chú) để tick, xem lại theo ngày/tháng.
Zero-Trust: mọi endpoint đều xác thực current_user từ HttpOnly Cookie và chỉ truy cập dữ liệu của chính người đó.
"""

import json
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from sqlmodel import Session

from src.backend.core.config import settings
from src.backend.models.database import get_session
from src.backend.models.schema import get_vn_today
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import AuthenticatedUser, get_current_user, verify_csrf_protection
from src.backend.services.diary_service import (
    MAX_NOTE_CHARS,
    MAX_PHOTO_BYTES,
    ChecklistDayOut,
    ChecklistEntryOut,
    ChecklistMonthOut,
    delete_today_entry,
    get_day,
    get_entry,
    MealPhotoItem,
    get_month,
    save_meal_photo,
    save_today_photo,
    update_note,
)
from src.backend.services.recap_service import WeeklyRecapOut, weekly_recap

router = APIRouter(prefix="/api/v1/diary", tags=["Meal Checklist"])


class NoteUpdate(BaseModel):
    note: str | None = Field(default=None, max_length=MAX_NOTE_CHARS)
    grams: float | None = Field(default=None, gt=0, le=3000, description="Số gam đã ăn (đổi thì calo được tính lại)")


@router.get("/day", response_model=ChecklistDayOut, summary="Checklist món ăn của một ngày (theo thực đơn đã đồng ý)")
def diary_day_endpoint(
    day: date | None = Query(default=None, alias="date", description="YYYY-MM-DD, mặc định hôm nay"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return get_day(session, current_user.id, day or get_vn_today())


@router.get("/month", response_model=ChecklistMonthOut, summary="Số món đã tick / tổng số món theo từng ngày trong tháng")
def diary_month_endpoint(
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM, mặc định tháng hiện tại"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    if month:
        year, mon = (int(x) for x in month.split("-"))
    else:
        today = get_vn_today()
        year, mon = today.year, today.month
    return get_month(session, current_user.id, year, mon)


@router.get("/week-recap", response_model=WeeklyRecapOut, summary="Nhìn lại 7 ngày: ảnh món, ghi chú, calo, cân nặng")
def diary_week_recap_endpoint(
    end: date | None = Query(default=None, description="Ngày cuối của tuần (YYYY-MM-DD), mặc định hôm nay"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return weekly_recap(session, current_user.id, end or get_vn_today())


@router.post(
    "/entries",
    response_model=ChecklistEntryOut,
    status_code=status.HTTP_201_CREATED,
    summary="Chụp ảnh một món trong thực đơn hôm nay (kèm ghi chú) -> tick món đó",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("diary_upload", settings.DATA_MUTATION_RATE_LIMIT))],
)
async def diary_upload_endpoint(
    meal_type: str = Form(...),
    food_id: int = Form(...),
    grams: float = Form(..., gt=0, le=3000, description="Số gam người dùng đã ăn – bắt buộc để tính calo"),
    note: str | None = Form(default=None),
    photo: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    data = await photo.read(MAX_PHOTO_BYTES + 1)
    try:
        return save_today_photo(session, current_user.id, meal_type, food_id, data, (photo.content_type or "").lower(), note, grams)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


_ITEMS = TypeAdapter(list[MealPhotoItem])


@router.post(
    "/meal-photo",
    response_model=list[ChecklistEntryOut],
    status_code=status.HTTP_201_CREATED,
    summary="Chụp 1 ảnh cho cả bữa hôm nay, nhập số gam từng món đã ăn -> tick các món đó",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("diary_upload", settings.DATA_MUTATION_RATE_LIMIT))],
)
async def diary_meal_photo_endpoint(
    meal_type: str = Form(...),
    items: str = Form(..., max_length=8000, description='JSON: [{"food_id": 1, "grams": 150, "note": "..."}]'),
    photo: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    try:
        parsed = _ITEMS.validate_python(json.loads(items))
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Danh sách món không hợp lệ.") from exc
    data = await photo.read(MAX_PHOTO_BYTES + 1)
    try:
        return save_meal_photo(session, current_user.id, meal_type, data, (photo.content_type or "").lower(), parsed)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.patch(
    "/entries/{entry_id}",
    response_model=ChecklistEntryOut,
    summary="Sửa ghi chú và/hoặc số gam của một món đã tick",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("diary_note", settings.DATA_MUTATION_RATE_LIMIT))],
)
def diary_note_endpoint(
    entry_id: int,
    body: NoteUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    try:
        fields = body.model_fields_set
        entry = update_note(session, current_user.id, entry_id,
                            **({"note": body.note} if "note" in fields else {}), grams=body.grams)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy món này.")
    return entry


@router.get("/entries/{entry_id}/photo", summary="Ảnh của một món đã tick")
def diary_photo_endpoint(
    entry_id: int,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    entry = get_entry(session, current_user.id, entry_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy ảnh.")
    return Response(content=entry.photo, media_type=entry.photo_content_type, headers={"Cache-Control": "private, max-age=86400"})


@router.delete(
    "/entries/{entry_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Bỏ tick một món của hôm nay",
    dependencies=[Depends(verify_csrf_protection), Depends(rate_limit_dependency("diary_delete", settings.DATA_MUTATION_RATE_LIMIT))],
)
def diary_delete_endpoint(
    entry_id: int,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    try:
        found = delete_today_entry(session, current_user.id, entry_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy món này.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
