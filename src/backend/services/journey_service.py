"""
src/backend/services/journey_service.py
Hành trình của tôi:
- "Ngày này…": ảnh món + ghi chú của 1 tuần / 1 tháng / 1 năm trước.
- Cột mốc: món đầu tiên, số món đã chụp, số ngày ghi nhật ký, ngày đầu chụp đủ món, cân nặng thay đổi
  theo mục tiêu, mục tiêu tuần hoàn thành, bạn đồng hành đầu tiên, huy hiệu.
Mọi cột mốc tính từ dữ liệu thật của người dùng, kèm ngày đạt được.
"""

from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel
from sqlalchemy.orm import defer
from sqlmodel import Session, col, or_, select

from src.backend.models.schema import BuddyLink, Goal, MealChecklistEntry, WeeklyGoal, WeightLog, get_vn_today
from src.backend.services.challenge_service import _daily_stats, get_challenges
from src.backend.services.coach_service import GOALS, _load as _load_coach_data, goal_title, goal_value

DISH_STEPS = (10, 50, 100, 200, 500, 1000)
DAY_STEPS = (7, 30, 60, 100, 200, 365)
WEIGHT_STEPS = (1, 2, 3, 5, 8, 10)
MAX_MEMORY_PHOTOS = 6


class MemoryPhoto(BaseModel):
    entry_id: int
    food_name: str
    meal_type: str
    note: str | None


class MemoryGroup(BaseModel):
    label: str  # "1 tháng trước"
    date: date
    photos: list[MemoryPhoto]


class Milestone(BaseModel):
    key: str
    title: str
    description: str
    date: date
    icon: str  # tên icon: camera, calendar, check, scale, target, users, award, sparkles


class JourneyOut(BaseModel):
    today: date
    memories: list[MemoryGroup]
    milestones: list[Milestone]
    totals: dict[str, int]  # dishes, active_days, notes


def _same_day_months_ago(today: date, months: int) -> date | None:
    y, m = today.year, today.month - months
    while m <= 0:
        m += 12
        y -= 1
    try:
        return date(y, m, today.day)
    except ValueError:
        return None  # vd 31/03 -> không có 31/02


def _memories(session: Session, user_id: int, today: date) -> list[MemoryGroup]:
    targets = [("1 tuần trước", today - timedelta(days=7)), ("1 tháng trước", _same_day_months_ago(today, 1)),
               ("1 năm trước", _same_day_months_ago(today, 12))]
    groups: list[MemoryGroup] = []
    for label, d in targets:
        if d is None:
            continue
        rows = session.exec(
            select(MealChecklistEntry).options(defer(MealChecklistEntry.photo))
            .where(MealChecklistEntry.user_id == user_id, MealChecklistEntry.entry_date == d)
            .order_by(col(MealChecklistEntry.note).is_(None), MealChecklistEntry.created_at)
        ).all()
        if rows:
            groups.append(MemoryGroup(label=label, date=d, photos=[
                MemoryPhoto(entry_id=r.id or 0, food_name=r.food_name, meal_type=r.meal_type, note=r.note) for r in rows[:MAX_MEMORY_PHOTOS]
            ]))
    return groups


def _weight_milestones(session: Session, user_id: int) -> list[Milestone]:
    goal = session.exec(select(Goal).where(Goal.user_id == user_id)).first()
    if goal is None or goal.goal_type not in ("lose_weight", "gain_muscle"):
        return []
    logs = session.exec(select(WeightLog).where(WeightLog.user_id == user_id).order_by(WeightLog.logged_date)).all()
    if len(logs) < 2:
        return []
    start = logs[0].weight_kg
    sign = -1 if goal.goal_type == "lose_weight" else 1
    verb = "Giảm" if sign < 0 else "Tăng"
    out: list[Milestone] = []
    for step in WEIGHT_STEPS:
        hit = next((w for w in logs if (w.weight_kg - start) * sign >= step), None)
        if hit:
            out.append(Milestone(key=f"weight_{step}", title=f"{verb} {step} kg", icon="scale", date=hit.logged_date,
                                 description=f"Từ {start:g} kg xuống {hit.weight_kg:g} kg." if sign < 0 else f"Từ {start:g} kg lên {hit.weight_kg:g} kg."))
    return out


def get_journey(session: Session, user_id: int) -> JourneyOut:
    today = get_vn_today()
    stats = _daily_stats(session, user_id)
    days = sorted(d for d, s in stats.items() if s.ticked and d <= today)
    milestones: list[Milestone] = []

    if days:
        first = session.exec(
            select(MealChecklistEntry).options(defer(MealChecklistEntry.photo))
            .where(MealChecklistEntry.user_id == user_id).order_by(MealChecklistEntry.created_at)
        ).first()
        if first:
            milestones.append(Milestone(key="first_photo", title="Chụp món đầu tiên", icon="camera", date=first.entry_date,
                                        description=f"Khởi đầu hành trình với {first.food_name}."))
        total = 0
        steps = list(DISH_STEPS)
        for d in days:
            total += len(stats[d].ticked)
            while steps and total >= steps[0]:
                milestones.append(Milestone(key=f"dishes_{steps[0]}", title=f"{steps[0]} món đã chụp", icon="sparkles", date=d,
                                            description="Bộ sưu tập món ăn của bạn ngày càng dày."))
                steps.pop(0)
        for step in DAY_STEPS:
            if len(days) >= step:
                milestones.append(Milestone(key=f"days_{step}", title=f"{step} ngày ghi nhật ký", icon="calendar", date=days[step - 1],
                                            description="Mỗi ngày một chút, thói quen đang hình thành."))
        full = next((d for d in days if stats[d].full), None)
        if full:
            milestones.append(Milestone(key="first_full_day", title="Ngày đầu chụp đủ món", icon="check", date=full,
                                        description="Ăn đúng toàn bộ thực đơn trong một ngày."))

    milestones += _weight_milestones(session, user_id)

    coach_data = _load_coach_data(session, user_id)
    for row in session.exec(select(WeeklyGoal).where(WeeklyGoal.user_id == user_id)).all():
        if row.goal_key not in GOALS:
            continue
        week = [row.week_start + timedelta(days=i) for i in range(7) if row.week_start + timedelta(days=i) <= today]
        reached = next((week[i] for i in range(len(week)) if goal_value(coach_data, row, week[: i + 1]) >= row.target), None)
        if reached:
            milestones.append(Milestone(key=f"weekly_{row.week_start.isoformat()}", title="Hoàn thành mục tiêu tuần", icon="target",
                                        date=reached, description=goal_title(row)))

    link = session.exec(
        select(BuddyLink).where(or_(BuddyLink.user_low_id == user_id, BuddyLink.user_high_id == user_id)).order_by(BuddyLink.created_at)
    ).first()
    if link:
        milestones.append(Milestone(key="first_buddy", title="Có bạn đồng hành đầu tiên", icon="users", date=link.created_at.date(),
                                    description="Cùng nhau giữ thói quen dễ hơn nhiều."))

    for c in get_challenges(session, user_id).challenges:
        if c.badge_earned_on:
            milestones.append(Milestone(key=f"badge_{c.id}", title=f"Huy hiệu: {c.title}", icon="award", date=c.badge_earned_on,
                                        description=c.description))

    milestones.sort(key=lambda m: (m.date, m.key), reverse=True)
    return JourneyOut(
        today=today,
        memories=_memories(session, user_id, today),
        milestones=milestones,
        totals={
            "dishes": sum(len(stats[d].ticked) for d in days),
            "active_days": len(days),
            "notes": sum(stats[d].notes for d in days),
        },
    )
