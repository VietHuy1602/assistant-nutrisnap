"""
src/backend/services/health_sync_service.py
Đồng bộ Health Connect: cân nặng -> nhật ký cân nặng (dùng chung kiểm tra hợp lệ của log_user_weight),
số bước chân mỗi ngày -> bảng daily_steps. Chỉ nhận dữ liệu 60 ngày gần nhất, bỏ qua giá trị bất thường.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field
from sqlmodel import Session, select

from src.backend.models.schema import DailySteps, WeightLog, get_vn_today, utc_now
from src.backend.services.goal_service import log_user_weight

MAX_DAYS_BACK = 60
MAX_STEPS_PER_DAY = 100_000


class WeightPoint(BaseModel):
    date: date
    kg: float


class StepsPoint(BaseModel):
    date: date
    steps: int = Field(ge=0)


class HealthSyncRequest(BaseModel):
    weights: list[WeightPoint] = Field(default_factory=list, max_length=200)
    steps: list[StepsPoint] = Field(default_factory=list, max_length=100)


class HealthSyncResult(BaseModel):
    weights_saved: int
    weights_skipped: int
    steps_saved: int


class StepsDay(BaseModel):
    date: date
    steps: int


class HealthSummary(BaseModel):
    connected: bool  # đã từng đồng bộ
    last_synced_at: datetime | None
    today_steps: int | None
    avg_steps_7: int | None
    days: list[StepsDay]  # 7 ngày gần nhất (có dữ liệu)
    latest_weight: float | None


def sync_health(session: Session, user_id: int, req: HealthSyncRequest) -> HealthSyncResult:
    today = get_vn_today()
    oldest = today - timedelta(days=MAX_DAYS_BACK)

    # Mỗi ngày lấy lần cân sau cùng
    latest_per_day: dict[date, float] = {}
    for w in sorted(req.weights, key=lambda w: w.date):
        if oldest <= w.date <= today:
            latest_per_day[w.date] = round(w.kg, 1)
    saved = skipped = 0
    for d, kg in sorted(latest_per_day.items()):
        existing = session.exec(select(WeightLog).where(WeightLog.user_id == user_id, WeightLog.logged_date == d)).first()
        if existing and abs(existing.weight_kg - kg) < 0.05:
            continue
        try:
            log_user_weight(session=session, authenticated_user_id=user_id, weight_kg=kg, logged_date=d)
            saved += 1
        except ValueError:
            session.rollback()
            skipped += 1  # ngoài 30–250 kg hoặc thay đổi bất thường

    steps_saved = 0
    for s in req.steps:
        if not (oldest <= s.date <= today) or s.steps > MAX_STEPS_PER_DAY:
            continue
        row = session.exec(select(DailySteps).where(DailySteps.user_id == user_id, DailySteps.day == s.date)).first()
        if row is None:
            row = DailySteps(user_id=user_id, day=s.date, steps=s.steps)
        else:
            row.steps, row.updated_at = s.steps, utc_now()
        session.add(row)
        steps_saved += 1
    session.commit()
    return HealthSyncResult(weights_saved=saved, weights_skipped=skipped, steps_saved=steps_saved)


def health_summary(session: Session, user_id: int) -> HealthSummary:
    today = get_vn_today()
    rows = session.exec(
        select(DailySteps).where(DailySteps.user_id == user_id, DailySteps.day > today - timedelta(days=7)).order_by(DailySteps.day)
    ).all()
    any_row = session.exec(select(DailySteps).where(DailySteps.user_id == user_id).order_by(DailySteps.updated_at.desc())).first()  # type: ignore[attr-defined]
    weight = session.exec(select(WeightLog).where(WeightLog.user_id == user_id).order_by(WeightLog.logged_date.desc())).first()  # type: ignore[attr-defined]
    today_row = next((r for r in rows if r.day == today), None)
    return HealthSummary(
        connected=any_row is not None,
        last_synced_at=any_row.updated_at if any_row else None,
        today_steps=today_row.steps if today_row else None,
        avg_steps_7=round(sum(r.steps for r in rows) / len(rows)) if rows else None,
        days=[StepsDay(date=r.day, steps=r.steps) for r in rows],
        latest_weight=weight.weight_kg if weight else None,
    )
