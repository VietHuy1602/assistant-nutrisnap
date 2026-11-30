"""
src/backend/services/coach_service.py
Coach tổng kết tuần: nhìn lại 7 ngày qua bằng số liệu thật của người dùng, đề xuất MỘT mục tiêu nhỏ
cho tuần, rồi theo dõi tiến độ (hỏi thăm giữa tuần).

Tổng kết và đề xuất dựa trên quy tắc từ dữ liệu checklist ảnh món (không gọi AI) để luôn chạy được và
không bịa số liệu. Người dùng có thể hỏi Coach (AI) thêm trong khung chat.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from pydantic import BaseModel
from sqlmodel import Session, select

from src.backend.models.schema import WeeklyGoal, get_vn_today
from src.backend.services.challenge_service import DayStat, _daily_stats
from src.backend.services.recap_service import weekly_recap


@dataclass(frozen=True)
class GoalTemplate:
    key: str
    title: str
    target: int
    unit: str
    value: Callable[[dict[date, DayStat], list[date]], int]
    baseline_text: Callable[[int], str]


def _days(stats: dict[date, DayStat], days: list[date], ok: Callable[[DayStat], bool]) -> int:
    return sum(1 for d in days if d in stats and ok(stats[d]))


GOALS: dict[str, GoalTemplate] = {
    "breakfast": GoalTemplate(
        "breakfast", "Ăn sáng 6/7 ngày", 6, "ngày",
        lambda st, ds: _days(st, ds, lambda s: s.breakfast),
        lambda v: f"Tuần qua bạn chụp bữa sáng {v}/7 ngày.",
    ),
    "veg": GoalTemplate(
        "veg", "Ăn món rau 5/7 ngày", 5, "ngày",
        lambda st, ds: _days(st, ds, lambda s: s.veg),
        lambda v: f"Tuần qua có {v}/7 ngày bạn ăn món rau trong thực đơn.",
    ),
    "full_days": GoalTemplate(
        "full_days", "Chụp đủ món 4 ngày", 4, "ngày",
        lambda st, ds: _days(st, ds, lambda s: s.full),
        lambda v: f"Tuần qua bạn chụp đủ món {v}/7 ngày.",
    ),
    "daily_photo": GoalTemplate(
        "daily_photo", "Chụp ít nhất 1 món mỗi ngày", 7, "ngày",
        lambda st, ds: _days(st, ds, lambda s: bool(s.ticked)),
        lambda v: f"Tuần qua bạn ghi nhật ký {v}/7 ngày.",
    ),
    "notes": GoalTemplate(
        "notes", "Viết ghi chú cho 10 món", 10, "món",
        lambda st, ds: sum(st[d].notes for d in ds if d in st),
        lambda v: f"Tuần qua bạn viết {v} ghi chú khi chụp món.",
    ),
}


class GoalProgress(BaseModel):
    key: str
    title: str
    target: int
    value: int
    unit: str
    done: bool


class GoalOption(BaseModel):
    key: str
    title: str
    reason: str


class WeeklyCheckinOut(BaseModel):
    today: date
    goal_week_start: date  # tuần áp dụng mục tiêu (Chủ nhật: tuần tới)
    goal_week_end: date
    stage: str  # pick | tracking | done
    starts_tomorrow: bool  # mục tiêu cho tuần bắt đầu từ ngày mai (chọn vào Chủ nhật)
    summary: list[str]  # vài câu tổng kết 7 ngày qua
    goal: GoalProgress | None
    options: list[GoalOption]
    midweek: bool  # thứ Tư–thứ Sáu: Coach hỏi thăm tiến độ
    message: str  # lời Coach ngắn gọn cho thẻ / thông báo


def goal_week_start(today: date) -> date:
    """Thứ Hai của tuần áp dụng: Chủ nhật lên kế hoạch cho tuần tới, các ngày khác là tuần hiện tại."""
    tomorrow = today + timedelta(days=1)
    return tomorrow - timedelta(days=tomorrow.weekday())


def _summary(session: Session, user_id: int, today: date) -> list[str]:
    r = weekly_recap(session, user_id, today)
    lines = [f"7 ngày qua bạn ăn theo thực đơn {r.days_with_ticks}/7 ngày, chụp {r.dishes_ticked} món."]
    if r.dishes_planned:
        lines[0] = lines[0][:-1] + f" ({round(r.dishes_ticked / r.dishes_planned * 100)}% thực đơn)."
    if r.weight_change is not None and r.weight_change != 0:
        lines.append(f"Cân nặng {'giảm' if r.weight_change < 0 else 'tăng'} {abs(r.weight_change)} kg.")
    if r.favorite_dish:
        lines.append(f"Món bạn khen nhiều nhất: {r.favorite_dish}.")
    if r.days_with_ticks == 0:
        lines = ["Tuần qua bạn chưa chụp món nào. Bắt đầu lại nhẹ nhàng với một mục tiêu nhỏ nhé."]
    return lines


def _options(stats: dict[date, DayStat], today: date) -> list[GoalOption]:
    last7 = [today - timedelta(days=i) for i in range(7)]
    scored = []
    for g in GOALS.values():
        value = g.value(stats, last7)
        scored.append((value / g.target, g, value))
    # Ưu tiên phần đang yếu nhất nhưng vẫn khả thi; bỏ mục tiêu đã đạt sẵn
    scored.sort(key=lambda x: x[0])
    picked = [x for x in scored if x[0] < 1][:3] or scored[:3]
    return [GoalOption(key=g.key, title=g.title, reason=g.baseline_text(v)) for _, g, v in picked]


def weekly_checkin(session: Session, user_id: int, today: date | None = None) -> WeeklyCheckinOut:
    today = today or get_vn_today()
    start = goal_week_start(today)
    end = start + timedelta(days=6)
    stats = _daily_stats(session, user_id)
    row = session.exec(select(WeeklyGoal).where(WeeklyGoal.user_id == user_id, WeeklyGoal.week_start == start)).first()

    goal = None
    if row and row.goal_key in GOALS:
        g = GOALS[row.goal_key]
        days = [start + timedelta(days=i) for i in range(7) if start + timedelta(days=i) <= today]
        value = g.value(stats, days)
        goal = GoalProgress(key=g.key, title=g.title, target=row.target, value=min(value, row.target), unit=g.unit, done=value >= row.target)

    stage = "pick" if goal is None else ("done" if goal.done else "tracking")
    midweek = today.weekday() in (2, 3, 4)
    if stage == "pick":
        message = "Mình đã tổng kết tuần của bạn. Chọn một mục tiêu nhỏ cho tuần " + ("tới" if start > today else "này") + " nhé!"
    elif stage == "done":
        message = f"Tuyệt vời! Bạn đã đạt mục tiêu “{goal.title}” tuần này."  # type: ignore[union-attr]
    else:
        remaining = goal.target - goal.value  # type: ignore[union-attr]
        message = f"Mục tiêu “{goal.title}”: đã được {goal.value}/{goal.target} {goal.unit}, còn {remaining} nữa."  # type: ignore[union-attr]
    return WeeklyCheckinOut(
        today=today,
        goal_week_start=start,
        goal_week_end=end,
        stage=stage,
        starts_tomorrow=start > today,
        summary=_summary(session, user_id, today),
        goal=goal,
        options=_options(stats, today) if stage == "pick" else [],
        midweek=midweek,
        message=message,
    )


def set_weekly_goal(session: Session, user_id: int, goal_key: str, today: date | None = None) -> WeeklyCheckinOut:
    if goal_key not in GOALS:
        raise ValueError("Mục tiêu không hợp lệ.")
    today = today or get_vn_today()
    start = goal_week_start(today)
    row = session.exec(select(WeeklyGoal).where(WeeklyGoal.user_id == user_id, WeeklyGoal.week_start == start)).first()
    if row is None:
        row = WeeklyGoal(user_id=user_id, week_start=start, goal_key=goal_key, target=GOALS[goal_key].target)
    else:
        row.goal_key, row.target = goal_key, GOALS[goal_key].target
    session.add(row)
    session.commit()
    return weekly_checkin(session, user_id, today)


def clear_weekly_goal(session: Session, user_id: int, today: date | None = None) -> WeeklyCheckinOut:
    today = today or get_vn_today()
    row = session.exec(select(WeeklyGoal).where(WeeklyGoal.user_id == user_id, WeeklyGoal.week_start == goal_week_start(today))).first()
    if row:
        session.delete(row)
        session.commit()
    return weekly_checkin(session, user_id, today)
