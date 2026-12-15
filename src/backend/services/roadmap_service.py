"""
src/backend/services/roadmap_service.py
Lộ trình tới mục tiêu cân nặng, dựa hoàn toàn trên dữ liệu người dùng đã ghi (không đoán):

1. Lộ trình: đường dự kiến từ cân nặng lúc đặt mục tiêu theo tốc độ đã chọn (goals.weekly_pace_kg),
   so với cân nặng thực tế (weight_logs) -> nhanh/đúng/chậm hơn bao nhiêu ngày, dự báo ngày đạt mục tiêu
   theo tốc độ thực tế 3 tuần gần nhất, các cột mốc mỗi 1 kg (2 kg nếu còn xa).
2. Calo thích ứng: TDEE thực tế ≈ calo nạp trung bình − (độ dốc cân nặng kg/ngày × 7700). Chỉ đề xuất khi đủ
   dữ liệu (≥ 10 ngày có ghi calo và ≥ 3 lần cân trải ≥ 10 ngày trong 21 ngày qua); người dùng bấm đồng ý mới đổi,
   mỗi lần đổi tối đa 200 kcal và không dưới ngưỡng an toàn 1200 (nữ) / 1500 (nam) kcal.
3. Ngân sách calo tuần: hạn mức ngày × 7; ngày đã ăn nhiều thì các ngày còn lại được san bớt đều, không dưới ngưỡng
   an toàn và không bao giờ gợi ý ăn quá hạn mức ngày.

Calo nạp lấy từ bảng meals/meal_items (bao gồm món chụp trong checklist có nhập số gam).
"""

from __future__ import annotations

import math
from datetime import date, timedelta

from pydantic import BaseModel
from sqlmodel import Session, select

from src.backend.models.schema import Goal, Meal, MealItem, WeightLog, get_vn_today, vn_date_of
from src.backend.services.goal_service import calculate_macro_split, calculate_target_calories

KCAL_PER_KG = 7700.0  # quy ước 1 kg mỡ ≈ 7700 kcal (cùng hằng số với goal_service)
WINDOW_DAYS = 21
MIN_INTAKE_DAYS = 10
MIN_WEIGHT_LOGS = 3
MIN_WEIGHT_SPAN_DAYS = 10
MIN_ADJUST_KCAL = 100
MAX_STEP_KCAL = 200


class RoadmapPoint(BaseModel):
    date: date
    weight: float


class Milestone(BaseModel):
    weight: float
    planned_date: date | None
    reached_date: date | None


class Adjustment(BaseModel):
    status: str  # ok | suggest | not_enough_data
    message: str
    intake_days: int = 0
    weight_logs: int = 0
    avg_intake: float | None = None
    weight_change_kg: float | None = None  # thay đổi theo đường xu hướng trong cửa sổ
    estimated_tdee: float | None = None
    current_target: float | None = None
    suggested_target: float | None = None


class WeekDay(BaseModel):
    date: date
    consumed: float
    is_today: bool
    is_future: bool


class WeeklyBudget(BaseModel):
    week_start: date
    week_end: date
    daily_target: float
    budget: float
    consumed: float  # tới hết hôm nay
    remaining: float
    days_left: int  # tính cả hôm nay
    today_allowance: float  # hôm nay nên ăn bao nhiêu để giữ đúng ngân sách tuần
    safety_floor: float
    unlogged_days: int = 0  # ngày đã qua chưa ghi bữa (được tính bằng hạn mức ngày)
    days: list[WeekDay]


class Roadmap(BaseModel):
    has_goal: bool
    goal_type: str | None = None
    start_date: date | None = None
    start_weight: float | None = None
    current_weight: float | None = None
    target_weight: float | None = None
    remaining_kg: float | None = None
    pace_kg_week: float | None = None
    planned_end_date: date | None = None
    actual_rate_kg_week: float | None = None  # theo 3 tuần gần nhất (âm = giảm)
    projected_end_date: date | None = None
    days_ahead: int | None = None  # > 0: nhanh hơn lộ trình, < 0: chậm hơn
    status: str = "no_goal"  # no_goal | maintain | need_weight | on_track | ahead | behind | reached | off_course
    message: str = ""
    planned: list[RoadmapPoint] = []
    actual: list[RoadmapPoint] = []
    milestones: list[Milestone] = []
    adjustment: Adjustment | None = None
    week: WeeklyBudget | None = None


# --------------------------------------------------------------------------- dữ liệu


def _goal(session: Session, user_id: int) -> Goal | None:
    return session.exec(select(Goal).where(Goal.user_id == user_id).order_by(Goal.updated_at.desc())).first()  # type: ignore[attr-defined]


def _weights(session: Session, user_id: int) -> list[RoadmapPoint]:
    """Mỗi ngày một giá trị (lần ghi sau cùng trong ngày)."""
    by_day: dict[date, float] = {}
    for w in session.exec(select(WeightLog).where(WeightLog.user_id == user_id).order_by(WeightLog.id)).all():  # type: ignore[arg-type]
        by_day[w.logged_date] = float(w.weight_kg)
    return [RoadmapPoint(date=d, weight=v) for d, v in sorted(by_day.items())]


def daily_intake(session: Session, user_id: int, start: date, end: date) -> dict[date, float]:
    """Tổng calo nạp mỗi ngày (giờ Việt Nam) từ meals/meal_items trong [start, end]."""
    rows = session.exec(
        select(Meal.logged_at, MealItem.estimated_calories)
        .join(MealItem, MealItem.meal_id == Meal.id)
        .where(Meal.user_id == user_id)
    ).all()
    out: dict[date, float] = {}
    for logged_at, kcal in rows:
        d = vn_date_of(logged_at)
        if start <= d <= end:
            out[d] = out.get(d, 0.0) + float(kcal or 0)
    return out


def _slope_per_day(points: list[RoadmapPoint]) -> float:
    """Độ dốc bình phương tối thiểu (kg/ngày) – bớt nhiễu hơn so với lấy hai điểm đầu cuối."""
    if len(points) < 2:
        return 0.0
    x0 = points[0].date
    xs = [(p.date - x0).days for p in points]
    ys = [p.weight for p in points]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / den if den else 0.0


def _n(x: float) -> str:
    """Số kiểu Việt Nam: 1.918 / 0,5 / -0,92 (không làm hỏng dấu phẩy trong câu)."""
    if float(x).is_integer():
        return f"{int(x):,}".replace(",", ".")
    return f"{x:,.2f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".")


def _floor(goal: Goal) -> float:
    return 1200.0 if (goal.gender or "").lower() == "female" else 1500.0


# --------------------------------------------------------------------------- 1. lộ trình


def _milestones(start: float, target: float, start_date: date, pace: float, actual: list[RoadmapPoint]) -> list[Milestone]:
    total = abs(target - start)
    if total < 0.5:
        return []
    step = 2.0 if total > 10 else 1.0
    sign = -1 if target < start else 1
    out: list[Milestone] = []
    k = 1
    while True:
        w = round(start + sign * step * k, 1)
        if (sign < 0 and w <= target) or (sign > 0 and w >= target):
            w = target
        planned = start_date + timedelta(days=math.ceil(abs(w - start) / pace * 7)) if pace > 0 else None
        reached = next((p.date for p in actual if p.date >= start_date and (p.weight <= w if sign < 0 else p.weight >= w)), None)
        out.append(Milestone(weight=w, planned_date=planned, reached_date=reached))
        if w == target:
            return out
        k += 1


def build_roadmap(session: Session, user_id: int, today: date | None = None) -> Roadmap:
    today = today or get_vn_today()
    goal = _goal(session, user_id)
    if goal is None:
        return Roadmap(has_goal=False, message="Hãy đặt mục tiêu để có lộ trình riêng cho bạn.")

    weights = _weights(session, user_id)
    start_date = vn_date_of(goal.updated_at)
    start_weight = float(goal.current_weight_kg)
    target = float(goal.target_weight)
    pace = float(goal.weekly_pace_kg or 0)
    actual = [p for p in weights if p.date >= start_date] or ([weights[-1]] if weights else [])
    current = actual[-1].weight if actual else start_weight
    road = Roadmap(
        has_goal=True, goal_type=goal.goal_type, start_date=start_date, start_weight=start_weight,
        current_weight=current, target_weight=target, remaining_kg=round(abs(target - current), 1), pace_kg_week=pace,
        actual=actual,
        adjustment=adaptive_adjustment(session, user_id, goal, weights, today),
        week=weekly_budget(session, user_id, goal, today),
    )

    if goal.goal_type == "maintain" or pace <= 0 or abs(target - start_weight) < 0.5:
        road.status = "maintain"
        road.message = f"Mục tiêu của bạn là giữ cân quanh {_n(target)} kg. Hiện tại: {_n(current)} kg."
        return road

    sign = -1 if target < start_weight else 1
    weeks_total = abs(target - start_weight) / pace
    road.planned_end_date = start_date + timedelta(days=math.ceil(weeks_total * 7))
    road.planned = [RoadmapPoint(date=start_date, weight=start_weight), RoadmapPoint(date=road.planned_end_date, weight=target)]
    road.milestones = _milestones(start_weight, target, start_date, pace, actual)

    if (sign < 0 and current <= target) or (sign > 0 and current >= target):
        road.status, road.message, road.remaining_kg = "reached", f"Bạn đã đạt mục tiêu {_n(target)} kg. Tuyệt vời!", 0.0
        return road

    if len(actual) < 2 or (actual[-1].date - actual[0].date).days < 7:
        road.status = "need_weight"
        road.message = (f"Dự kiến đạt {_n(target)} kg vào {road.planned_end_date:%d/%m/%Y} nếu đi đúng tốc độ {_n(pace)} kg/tuần. "
                        "Ghi cân nặng ít nhất 2 lần cách nhau 1 tuần để xem bạn đang nhanh hay chậm hơn lộ trình.")
        return road

    # So với đường dự kiến hôm nay
    elapsed_weeks = (today - start_date).days / 7
    expected_today = start_weight + sign * min(pace * elapsed_weeks, abs(target - start_weight))
    progress_vs_plan = (current - expected_today) * sign  # > 0: đã đi xa hơn đường dự kiến (nhanh hơn)
    road.days_ahead = int(round(progress_vs_plan / pace * 7))

    recent = [p for p in actual if p.date >= today - timedelta(days=WINDOW_DAYS)]
    if len(recent) >= 2 and (recent[-1].date - recent[0].date).days >= 7:
        rate = _slope_per_day(recent) * 7
        road.actual_rate_kg_week = round(rate, 2)
        if rate * sign > 0.02:
            road.projected_end_date = today + timedelta(days=math.ceil(abs(target - current) / abs(rate) * 7))

    if road.actual_rate_kg_week is not None and road.actual_rate_kg_week * sign <= 0.02:
        road.status = "off_course"
        road.message = ("3 tuần gần đây cân nặng chưa đi đúng hướng mục tiêu. "
                        "Xem đề xuất điều chỉnh calo bên dưới hoặc hỏi Coach để tìm nguyên nhân.")
    elif road.days_ahead >= 3:
        road.status, road.message = "ahead", f"Bạn đang nhanh hơn lộ trình {road.days_ahead} ngày."
    elif road.days_ahead <= -3:
        road.status, road.message = "behind", f"Bạn đang chậm hơn lộ trình {-road.days_ahead} ngày – không sao, cứ đều đặn là được."
    else:
        road.status, road.message = "on_track", "Bạn đang đi đúng lộ trình."
    if road.projected_end_date:
        road.message += f" Theo tốc độ 3 tuần gần nhất, dự kiến đạt {_n(target)} kg vào {road.projected_end_date:%d/%m/%Y}."
    return road


# --------------------------------------------------------------------------- 2. calo thích ứng


def adaptive_adjustment(session: Session, user_id: int, goal: Goal, weights: list[RoadmapPoint], today: date) -> Adjustment:
    end = today - timedelta(days=1)  # hôm nay chưa ăn xong
    start = end - timedelta(days=WINDOW_DAYS - 1)
    intake = {d: v for d, v in daily_intake(session, user_id, start, end).items() if v > 0}
    win_w = [p for p in weights if start <= p.date <= end]
    span = (win_w[-1].date - win_w[0].date).days if len(win_w) >= 2 else 0
    base = Adjustment(status="not_enough_data", message="", intake_days=len(intake), weight_logs=len(win_w),
                      current_target=round(goal.target_calories))
    missing = []
    if len(intake) < MIN_INTAKE_DAYS:
        missing.append(f"ghi đủ bữa thêm {MIN_INTAKE_DAYS - len(intake)} ngày")
    if len(win_w) < MIN_WEIGHT_LOGS or span < MIN_WEIGHT_SPAN_DAYS:
        missing.append(f"cân ít nhất {MIN_WEIGHT_LOGS} lần trải trên {MIN_WEIGHT_SPAN_DAYS} ngày")
    if missing:
        base.message = ("Để biết cơ thể bạn thực sự tiêu hao bao nhiêu, cần " + " và ".join(missing)
                        + f" trong {WINDOW_DAYS} ngày gần nhất.")
        return base

    avg_intake = sum(intake.values()) / len(intake)
    slope = _slope_per_day(win_w)
    tdee_est = avg_intake - slope * KCAL_PER_KG
    base.avg_intake = round(avg_intake)
    base.weight_change_kg = round(slope * span, 2)
    base.estimated_tdee = round(tdee_est)
    try:
        ideal, _ = calculate_target_calories(tdee_est, goal.goal_type, goal.weekly_pace_kg, goal.gender, goal.current_weight_kg)
    except ValueError:
        ideal = tdee_est
    diff = ideal - goal.target_calories
    if abs(diff) < MIN_ADJUST_KCAL:
        base.status = "ok"
        base.message = (f"Calo thực tế cơ thể bạn tiêu hao khoảng {_n(round(tdee_est))} kcal/ngày – hạn mức hiện tại "
                        f"{_n(round(goal.target_calories))} kcal vẫn phù hợp.")
        return base
    step = max(-MAX_STEP_KCAL, min(MAX_STEP_KCAL, diff))
    suggested = max(_floor(goal), round(goal.target_calories + step))
    if abs(suggested - goal.target_calories) < MIN_ADJUST_KCAL:
        base.status = "ok"
        base.message = "Hạn mức hiện tại đã ở mức an toàn tối thiểu, không đề xuất giảm thêm."
        return base
    base.status = "suggest"
    base.suggested_target = suggested
    direction, word = ("giảm", "xuống") if suggested < goal.target_calories else ("tăng", "lên")
    change = ("+" if base.weight_change_kg > 0 else "") + _n(base.weight_change_kg)
    base.message = (f"{WINDOW_DAYS} ngày qua bạn ăn trung bình {_n(round(avg_intake))} kcal/ngày và cân nặng thay đổi "
                    f"{change} kg, nghĩa là cơ thể tiêu hao khoảng {_n(round(tdee_est))} kcal/ngày. "
                    f"Đề xuất {direction} hạn mức từ {_n(round(goal.target_calories))} {word} {_n(suggested)} kcal/ngày.")
    return base


def apply_adjustment(session: Session, user_id: int, today: date | None = None) -> Roadmap:
    """Người dùng đồng ý: cập nhật hạn mức calo và macro theo đề xuất hiện tại (tính lại ở server, không tin client)."""
    today = today or get_vn_today()
    goal = _goal(session, user_id)
    if goal is None:
        raise ValueError("Bạn chưa có mục tiêu.")
    adj = adaptive_adjustment(session, user_id, goal, _weights(session, user_id), today)
    if adj.status != "suggest" or adj.suggested_target is None:
        raise ValueError("Hiện chưa có đề xuất điều chỉnh nào.")
    goal.target_calories = float(adj.suggested_target)
    macros = calculate_macro_split(goal.target_calories, goal.goal_type)
    goal.target_protein_g, goal.target_carbs_g, goal.target_fat_g = macros["protein_g"], macros["carbs_g"], macros["fat_g"]
    if adj.estimated_tdee:
        goal.tdee_calories = float(adj.estimated_tdee)
    # Không đổi updated_at / current_weight_kg: đó là mốc bắt đầu của lộ trình
    session.add(goal)
    session.commit()
    return build_roadmap(session, user_id, today)


# --------------------------------------------------------------------------- 4. ngân sách tuần


def weekly_budget(session: Session, user_id: int, goal: Goal, today: date) -> WeeklyBudget:
    start = today - timedelta(days=today.weekday())  # thứ Hai
    end = start + timedelta(days=6)
    intake = daily_intake(session, user_id, start, end)
    daily = float(goal.target_calories)
    budget = daily * 7
    consumed = sum(v for d, v in intake.items() if d <= today)
    # Ngày đã qua mà chưa ghi bữa nào là "chưa biết", không phải đã nhịn: tính bằng hạn mức ngày để không khuyên ăn bù
    past_days = [start + timedelta(days=i) for i in range((today - start).days)]
    unlogged = [d for d in past_days if intake.get(d, 0) <= 0]
    before_today = sum(intake.get(d, 0.0) for d in past_days) + daily * len(unlogged)
    days_left = (end - today).days + 1
    floor = _floor(goal)
    allowance = (budget - before_today) / days_left
    # Chỉ san bớt khi đã ăn vượt (không dưới ngưỡng sàn); không khuyên ăn quá hạn mức ngày vì ngày ghi thiếu
    # bữa trông giống như ăn ít
    allowance = max(floor, min(daily, allowance))
    return WeeklyBudget(
        week_start=start, week_end=end, daily_target=round(daily), budget=round(budget), consumed=round(consumed),
        remaining=round(budget - consumed), days_left=days_left, today_allowance=round(allowance), safety_floor=floor,
        unlogged_days=len(unlogged),
        days=[WeekDay(date=start + timedelta(days=i), consumed=round(intake.get(start + timedelta(days=i), 0.0)),
                      is_today=start + timedelta(days=i) == today, is_future=start + timedelta(days=i) > today) for i in range(7)],
    )
