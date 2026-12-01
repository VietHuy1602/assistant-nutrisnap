"""
src/backend/services/coach_service.py
Coach tổng kết tuần: nhìn lại 7 ngày qua bằng số liệu thật của người dùng, đề xuất nhiều mục tiêu nhỏ
đa dạng (ghi nhật ký, dinh dưỡng, vận động, khám phá món, theo dõi cân nặng) với chỉ tiêu vừa sức theo
mức hiện tại của chính người đó; người dùng chọn MỘT mục tiêu cho tuần rồi Coach theo dõi tiến độ.

Tổng kết và đề xuất dựa trên quy tắc từ dữ liệu checklist ảnh món (không gọi AI) để luôn chạy được và
không bịa số liệu. Người dùng có thể hỏi Coach (AI) thêm trong khung chat.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from pydantic import BaseModel
from sqlmodel import Session, select

from src.backend.models.schema import DailySteps, WeeklyGoal, WeightLog, get_vn_today
from src.backend.services.challenge_service import DayStat, _daily_stats
from src.backend.services.recap_service import weekly_recap


@dataclass
class CoachData:
    """Dữ liệu thật của người dùng dùng để đề xuất và tính tiến độ mục tiêu tuần."""

    stats: dict[date, DayStat]
    steps: dict[date, int]
    weight_days: set[date]
    first_seen: dict[int, date]  # món (food_id) -> ngày đầu tiên chụp


def _load(session: Session, user_id: int) -> CoachData:
    stats = _daily_stats(session, user_id)
    steps = {r.day: r.steps for r in session.exec(select(DailySteps).where(DailySteps.user_id == user_id)).all()}
    weight_days = {r.logged_date for r in session.exec(select(WeightLog).where(WeightLog.user_id == user_id)).all()}
    first_seen: dict[int, date] = {}
    for d in sorted(stats):
        for _, fid in stats[d].ticked:
            first_seen.setdefault(fid, d)
    return CoachData(stats, steps, weight_days, first_seen)


def _days(data: CoachData, days: list[date], ok: Callable[[DayStat], bool]) -> int:
    return sum(1 for d in days if d in data.stats and ok(data.stats[d]))


def _meals(s: DayStat) -> set[str]:
    return {mt for mt, _ in s.ticked}


def _new_dishes(data: CoachData, days: list[date]) -> int:
    """Số món lần đầu tiên được chụp trong các ngày này (thử món mới)."""
    return sum(1 for d in data.first_seen.values() if d in days)


def _round_steps(x: float) -> int:
    return int(max(4000, min(12000, round(x / 500) * 500)))


@dataclass(frozen=True)
class GoalTemplate:
    key: str
    category: str  # nhóm để đề xuất đa dạng
    unit: str
    title: Callable[[int, int], str]  # (chỉ tiêu, tham số) -> tên mục tiêu
    value: Callable[[CoachData, list[date], int], int]  # tiến độ trong các ngày, với tham số
    baseline_text: Callable[[int, int], str]  # (mức tuần qua, tham số) -> lý do dựa trên số liệu
    target: Callable[[int], int]  # mức tuần qua -> chỉ tiêu vừa sức
    cap: int  # mức tối đa có nghĩa (đạt rồi thì không đề xuất)
    available: Callable[[CoachData], bool] = lambda data: True
    param: Callable[[CoachData], int] = lambda data: 0


def _step_up(base: int, add: int, low: int, cap: int) -> int:
    """Chỉ tiêu = mức hiện tại + một bước vừa sức, trong khoảng [low, cap]."""
    return max(low, min(cap, base + add))


def _steps_param(data: CoachData) -> int:
    recent = [v for d, v in data.steps.items() if v > 0 and d >= max(data.steps) - timedelta(days=13)] if data.steps else []
    return _round_steps(sum(recent) / len(recent) * 1.1) if recent else 6000


GOALS: dict[str, GoalTemplate] = {
    # --- Ghi nhật ký ---
    "daily_photo": GoalTemplate(
        "daily_photo", "Ghi nhật ký", "ngày",
        lambda t, p: "Chụp ít nhất 1 món mỗi ngày" if t >= 7 else f"Chụp ít nhất 1 món {t}/7 ngày",
        lambda d, ds, p: _days(d, ds, lambda s: bool(s.ticked)),
        lambda v, p: f"Tuần qua bạn ghi nhật ký {v}/7 ngày.",
        lambda v: _step_up(v, 2, 3, 7), 7,
    ),
    "full_days": GoalTemplate(
        "full_days", "Ghi nhật ký", "ngày",
        lambda t, p: f"Chụp đủ món theo thực đơn {t} ngày",
        lambda d, ds, p: _days(d, ds, lambda s: s.full),
        lambda v, p: f"Tuần qua bạn chụp đủ món {v}/7 ngày.",
        lambda v: _step_up(v, 2, 2, 6), 6,
    ),
    "notes": GoalTemplate(
        "notes", "Ghi nhật ký", "món",
        lambda t, p: f"Viết ghi chú cho {t} món",
        lambda d, ds, p: sum(d.stats[x].notes for x in ds if x in d.stats),
        lambda v, p: f"Tuần qua bạn viết {v} ghi chú khi chụp món – ghi chú giúp thực đơn sau hợp khẩu vị hơn.",
        lambda v: _step_up(v, 5, 5, 20), 20,
    ),
    # --- Dinh dưỡng ---
    "breakfast": GoalTemplate(
        "breakfast", "Dinh dưỡng", "ngày",
        lambda t, p: f"Ăn sáng {t}/7 ngày",
        lambda d, ds, p: _days(d, ds, lambda s: s.breakfast),
        lambda v, p: f"Tuần qua bạn chụp bữa sáng {v}/7 ngày.",
        lambda v: _step_up(v, 2, 3, 7), 7,
    ),
    "veg": GoalTemplate(
        "veg", "Dinh dưỡng", "ngày",
        lambda t, p: f"Ăn món rau {t}/7 ngày",
        lambda d, ds, p: _days(d, ds, lambda s: s.veg),
        lambda v, p: f"Tuần qua có {v}/7 ngày bạn ăn món rau trong thực đơn.",
        lambda v: _step_up(v, 2, 3, 7), 7,
    ),
    "three_meals": GoalTemplate(
        "three_meals", "Dinh dưỡng", "ngày",
        lambda t, p: f"Ăn đủ 3 bữa chính {t} ngày",
        lambda d, ds, p: _days(d, ds, lambda s: {"breakfast", "lunch", "dinner"} <= _meals(s)),
        lambda v, p: f"Tuần qua có {v}/7 ngày bạn chụp đủ sáng, trưa và tối – ăn đều bữa giúp đỡ ăn vặt.",
        lambda v: _step_up(v, 2, 3, 7), 7,
    ),
    "dinner": GoalTemplate(
        "dinner", "Dinh dưỡng", "ngày",
        lambda t, p: f"Ăn bữa tối theo thực đơn {t}/7 ngày",
        lambda d, ds, p: _days(d, ds, lambda s: "dinner" in _meals(s)),
        lambda v, p: f"Tuần qua bạn chụp bữa tối {v}/7 ngày.",
        lambda v: _step_up(v, 2, 3, 7), 7,
    ),
    # --- Khám phá ---
    "new_dishes": GoalTemplate(
        "new_dishes", "Khám phá", "món",
        lambda t, p: f"Thử {t} món mới",
        lambda d, ds, p: _new_dishes(d, ds),
        lambda v, p: f"Tuần qua bạn thử {v} món lần đầu – đổi món giúp đủ chất và đỡ ngán.",
        lambda v: _step_up(v, 1, 2, 5), 5,
    ),
    # --- Vận động (chỉ khi đã kết nối Health Connect) ---
    "steps": GoalTemplate(
        "steps", "Vận động", "ngày",
        lambda t, p: f"Đi {p:,} bước {t}/7 ngày".replace(",", "."),
        lambda d, ds, p: sum(1 for x in ds if d.steps.get(x, 0) >= p),
        lambda v, p: f"Tuần qua có {v}/7 ngày bạn đi đủ {p:,} bước (mức trung bình gần đây của bạn + 10%).".replace(",", "."),
        lambda v: _step_up(v, 2, 3, 6), 6,
        available=lambda d: bool(d.steps),
        param=_steps_param,
    ),
    "active_days": GoalTemplate(
        "active_days", "Vận động", "ngày",
        lambda t, p: f"Có số bước được ghi nhận {t}/7 ngày",
        lambda d, ds, p: sum(1 for x in ds if d.steps.get(x, 0) > 0),
        lambda v, p: f"Tuần qua có {v}/7 ngày điện thoại ghi nhận bước chân – mở app mỗi ngày để đồng bộ.",
        lambda v: _step_up(v, 2, 4, 7), 7,
        available=lambda d: bool(d.steps),
    ),
    # --- Theo dõi ---
    "weigh_in": GoalTemplate(
        "weigh_in", "Theo dõi", "lần",
        lambda t, p: f"Cân và ghi cân nặng {t} lần",
        lambda d, ds, p: sum(1 for x in ds if x in d.weight_days),
        lambda v, p: f"Tuần qua bạn ghi cân nặng {v} lần – cân đều giúp thấy xu hướng thật.",
        lambda v: _step_up(v, 1, 2, 4), 4,
    ),
}

CATEGORY_ORDER = ["Dinh dưỡng", "Ghi nhật ký", "Vận động", "Khám phá", "Theo dõi"]
MAX_OPTIONS = 6


def _difficulty(base: int, target: int) -> str:
    gap = target - base
    return "Dễ" if gap <= 1 else ("Vừa" if gap <= 3 else "Thử thách")


class GoalProgress(BaseModel):
    key: str
    title: str
    category: str = ""
    target: int
    value: int
    unit: str
    done: bool


class GoalOption(BaseModel):
    key: str
    title: str
    reason: str  # lý do dựa trên số liệu tuần qua
    category: str = ""
    difficulty: str = ""  # Dễ / Vừa / Thử thách
    target: int = 0
    unit: str = ""
    recommended: bool = False  # Coach đề xuất nhất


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


def _week_target(g: GoalTemplate, data: CoachData, base: int, param: int, today: date) -> int:
    """Chỉ tiêu vừa sức; nếu chọn giữa tuần thì không nhiều hơn số ngày còn có thể làm trong tuần."""
    target = g.target(base)
    if g.unit == "ngày":
        week = [goal_week_start(today) + timedelta(days=i) for i in range(7)]
        done_so_far = g.value(data, [d for d in week if d < today], param)
        days_left = sum(1 for d in week if d >= today)
        target = max(1, min(target, done_so_far + days_left))
    return target


def _options(data: CoachData, today: date, limit: int = MAX_OPTIONS + 1) -> list[GoalOption]:
    """Đề xuất tối đa 6 mục tiêu từ dữ liệu thật: ưu tiên phần còn yếu, chỉ tiêu vừa sức, trải đều các nhóm."""
    last7 = [today - timedelta(days=i) for i in range(7)]
    scored = []
    for g in GOALS.values():
        if not g.available(data):
            continue
        p = g.param(data)
        base = g.value(data, last7, p)
        if base >= g.cap:
            continue  # đã làm tốt sẵn: không cần đặt mục tiêu này
        target = _week_target(g, data, base, p, today)
        need = 1 - base / g.cap  # còn càng xa mức tốt thì càng nên làm
        scored.append((need, g, base, target, p))
    scored.sort(key=lambda x: (-x[0], CATEGORY_ORDER.index(x[1].category)))

    # Mỗi nhóm lấy mục tiêu cần nhất trước để đa dạng, sau đó lấp đầy theo mức cần
    picked, seen = [], set()
    for item in scored:
        if item[1].category not in seen:
            picked.append(item)
            seen.add(item[1].category)
    for item in scored:
        if item not in picked:
            picked.append(item)
    picked = picked[:limit]
    return [
        GoalOption(key=g.key, title=g.title(t, p), reason=g.baseline_text(b, p), category=g.category,
                   difficulty=_difficulty(b, t), target=t, unit=g.unit, recommended=i == 0)
        for i, (_, g, b, t, p) in enumerate(picked)
    ]


def goal_title(row: WeeklyGoal) -> str:
    g = GOALS.get(row.goal_key)
    return g.title(row.target, row.param or 0) if g else row.goal_key


def goal_value(data: CoachData, row: WeeklyGoal, days: list[date]) -> int:
    g = GOALS.get(row.goal_key)
    return g.value(data, days, row.param or 0) if g else 0


def weekly_checkin(session: Session, user_id: int, today: date | None = None) -> WeeklyCheckinOut:
    today = today or get_vn_today()
    start = goal_week_start(today)
    end = start + timedelta(days=6)
    data = _load(session, user_id)
    row = session.exec(select(WeeklyGoal).where(WeeklyGoal.user_id == user_id, WeeklyGoal.week_start == start)).first()

    goal = None
    if row and row.goal_key in GOALS:
        g = GOALS[row.goal_key]
        days = [start + timedelta(days=i) for i in range(7) if start + timedelta(days=i) <= today]
        value = goal_value(data, row, days)
        goal = GoalProgress(key=g.key, title=goal_title(row), category=g.category, target=row.target,
                            value=min(value, row.target), unit=g.unit, done=value >= row.target)

    stage = "pick" if goal is None else ("done" if goal.done else "tracking")
    midweek = today.weekday() in (2, 3, 4)
    if stage == "pick":
        message = "Mình đã tổng kết tuần của bạn. Chọn một mục tiêu nhỏ cho tuần " + ("tới" if start > today else "này") + " nhé!"
    elif stage == "done":
        message = f"Tuyệt vời! Bạn đã đạt mục tiêu “{goal.title}” tuần này."  # type: ignore[union-attr]
    else:
        remaining = goal.target - goal.value  # type: ignore[union-attr]
        message = f"Mục tiêu “{goal.title}”: đã được {goal.value}/{goal.target} {goal.unit}, còn {remaining} nữa."  # type: ignore[union-attr]
    options = [o for o in _options(data, today) if not goal or o.key != goal.key][:MAX_OPTIONS]
    for i, o in enumerate(options):
        o.recommended = i == 0
    return WeeklyCheckinOut(
        today=today,
        goal_week_start=start,
        goal_week_end=end,
        stage=stage,
        starts_tomorrow=start > today,
        summary=_summary(session, user_id, today),
        goal=goal,
        # Luôn kèm lựa chọn (trừ mục tiêu đang dùng) để người dùng đổi mục tiêu mà không mất mục tiêu cũ
        options=options,
        midweek=midweek,
        message=message,
    )


def set_weekly_goal(session: Session, user_id: int, goal_key: str, today: date | None = None) -> WeeklyCheckinOut:
    if goal_key not in GOALS:
        raise ValueError("Mục tiêu không hợp lệ.")
    today = today or get_vn_today()
    start = goal_week_start(today)
    g = GOALS[goal_key]
    data = _load(session, user_id)
    if not g.available(data):
        raise ValueError("Mục tiêu này cần dữ liệu bạn chưa có (ví dụ: kết nối sức khỏe).")
    # Chỉ tiêu vừa sức tính từ chính số liệu 7 ngày qua của người dùng
    param = g.param(data)
    base = g.value(data, [today - timedelta(days=i) for i in range(7)], param)
    target = _week_target(g, data, base, param, today)
    row = session.exec(select(WeeklyGoal).where(WeeklyGoal.user_id == user_id, WeeklyGoal.week_start == start)).first()
    if row is None:
        row = WeeklyGoal(user_id=user_id, week_start=start, goal_key=goal_key, target=target, param=param or None)
    else:
        row.goal_key, row.target, row.param = goal_key, target, param or None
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
