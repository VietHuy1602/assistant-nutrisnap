"""
src/backend/services/health_sync_service.py
Đồng bộ Health Connect: cân nặng -> nhật ký cân nặng (dùng chung kiểm tra hợp lệ của log_user_weight),
số bước chân và calo vận động (do thiết bị đo) mỗi ngày -> bảng daily_steps. Chỉ nhận dữ liệu 60 ngày gần nhất,
bỏ qua giá trị bất thường.

Năng lượng tiêu hao trong ngày = BMR (Mifflin–St Jeor, tính khi đặt mục tiêu; hôm nay tính theo phần ngày đã qua)
+ calo vận động đo được. Ăn thêm nhờ vận động: 50% calo vận động, tối đa 300 kcal/ngày (quy tắc an toàn của app).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field
from sqlmodel import Session, select

from src.backend.models.schema import VN_TIMEZONE, DailySteps, Goal, WeightLog, get_vn_today, utc_now
from src.backend.services.goal_service import log_user_weight

MAX_DAYS_BACK = 60
MAX_STEPS_PER_DAY = 100_000
MAX_ACTIVE_KCAL_PER_DAY = 5000
ACTIVITY_EAT_BACK_RATIO = 0.5  # chỉ cộng một nửa calo vận động vào hạn mức ăn
ACTIVITY_EAT_BACK_MAX = 300


class WeightPoint(BaseModel):
    date: date
    kg: float


class StepsPoint(BaseModel):
    date: date
    steps: int = Field(ge=0)


class ActiveCaloriesPoint(BaseModel):
    date: date
    kcal: float = Field(ge=0)


class HealthSyncRequest(BaseModel):
    weights: list[WeightPoint] = Field(default_factory=list, max_length=200)
    steps: list[StepsPoint] = Field(default_factory=list, max_length=100)
    active_calories: list[ActiveCaloriesPoint] = Field(default_factory=list, max_length=100)


class HealthSyncResult(BaseModel):
    weights_saved: int
    weights_skipped: int
    steps_saved: int
    active_saved: int = 0


class EnergyDay(BaseModel):
    date: date
    has_goal: bool
    bmr_day: float | None  # BMR cả ngày (từ mục tiêu)
    bmr_so_far: float | None  # hôm nay: theo phần ngày đã trôi qua; ngày cũ: cả ngày
    active_kcal: float | None  # None: chưa có dữ liệu calo vận động từ Health Connect
    total_burned: float | None
    activity_bonus: float  # được ăn thêm nhờ vận động
    health_connected: bool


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
    session.flush()

    active_saved = 0
    for a in req.active_calories:
        if not (oldest <= a.date <= today) or a.kcal > MAX_ACTIVE_KCAL_PER_DAY:
            continue
        row = session.exec(select(DailySteps).where(DailySteps.user_id == user_id, DailySteps.day == a.date)).first()
        if row is None:
            row = DailySteps(user_id=user_id, day=a.date, steps=0)
        row.active_kcal, row.updated_at = round(a.kcal, 1), utc_now()
        session.add(row)
        active_saved += 1
    session.commit()
    return HealthSyncResult(weights_saved=saved, weights_skipped=skipped, steps_saved=steps_saved, active_saved=active_saved)


def energy_for_day(session: Session, user_id: int, day: date | None = None, now: datetime | None = None) -> EnergyDay:
    """Tổng calo đã tiêu thụ trong ngày = BMR (theo phần ngày đã qua nếu là hôm nay) + calo vận động đo được."""
    today = get_vn_today()
    day = day or today
    goal = session.exec(select(Goal).where(Goal.user_id == user_id).order_by(Goal.updated_at.desc())).first()  # type: ignore[attr-defined]
    row = session.exec(select(DailySteps).where(DailySteps.user_id == user_id, DailySteps.day == day)).first()
    connected = session.exec(select(DailySteps.id).where(DailySteps.user_id == user_id)).first() is not None
    active = float(row.active_kcal) if row and row.active_kcal is not None else None
    bmr_day = float(goal.bmr_calories) if goal else None
    bmr_so_far = None
    if bmr_day is not None:
        if day == today:
            vn_now = (now or datetime.now(VN_TIMEZONE)).astimezone(VN_TIMEZONE)
            fraction = (vn_now.hour * 60 + vn_now.minute) / 1440
            bmr_so_far = round(bmr_day * fraction)
        elif day < today:
            bmr_so_far = round(bmr_day)
        else:
            bmr_so_far = 0
    total = None if bmr_so_far is None else round(bmr_so_far + (active or 0))
    bonus = round(min(ACTIVITY_EAT_BACK_MAX, (active or 0) * ACTIVITY_EAT_BACK_RATIO))
    return EnergyDay(date=day, has_goal=goal is not None, bmr_day=round(bmr_day) if bmr_day else None, bmr_so_far=bmr_so_far,
                     active_kcal=round(active) if active is not None else None, total_burned=total, activity_bonus=bonus,
                     health_connected=connected)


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
