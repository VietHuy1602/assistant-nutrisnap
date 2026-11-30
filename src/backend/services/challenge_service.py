"""
src/backend/services/challenge_service.py
Thử thách ngắn hạn & huy hiệu, tính trực tiếp từ lịch sử checklist (ảnh món theo thực đơn đã đồng ý).
Không cần bảng riêng: huy hiệu = thử thách đã từng hoàn thành, kèm ngày hoàn thành đầu tiên.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta

from pydantic import BaseModel
from sqlalchemy.orm import defer
from sqlmodel import Session, select

from src.backend.models.schema import MealChecklistEntry, get_vn_today
from src.backend.services.diary_service import _plan_days, _planned_items


@dataclass
class DayStat:
    ticked: set[tuple[str, int]] = field(default_factory=set)
    planned: set[tuple[str, int]] = field(default_factory=set)
    veg_ids: set[tuple[str, int]] = field(default_factory=set)
    notes: int = 0

    @property
    def full(self) -> bool:
        return bool(self.planned) and self.planned <= self.ticked

    @property
    def breakfast(self) -> bool:
        return any(mt == "breakfast" for mt, _ in self.ticked)

    @property
    def veg(self) -> bool:
        return bool(self.veg_ids & self.ticked)


class ChallengeOut(BaseModel):
    id: str
    title: str
    description: str
    icon: str  # tên biểu tượng (sunrise, salad, trophy, calendar, camera, award, pen)
    progress: int
    target: int
    completed: bool  # đang đạt ở thời điểm hiện tại (hoặc đã đạt với thử thách tích lũy)
    badge_earned_on: date | None  # lần đầu đạt được -> huy hiệu


class ChallengesOut(BaseModel):
    today: date
    challenges: list[ChallengeOut]
    badges_earned: int


def _daily_stats(session: Session, user_id: int) -> dict[date, DayStat]:
    stats: dict[date, DayStat] = {}
    for key, (_, day) in _plan_days(session, user_id).items():
        d = date.fromisoformat(key)
        s = stats.setdefault(d, DayStat())
        for mt, items in _planned_items(day).items():
            for it in items:
                s.planned.add((mt, it["food_id"]))
                if it.get("role") == "veg":
                    s.veg_ids.add((mt, it["food_id"]))
    for e in session.exec(select(MealChecklistEntry).options(defer(MealChecklistEntry.photo)).where(MealChecklistEntry.user_id == user_id)).all():
        s = stats.setdefault(e.entry_date, DayStat())
        s.ticked.add((e.meal_type, e.food_id))
        s.notes += 1 if e.note else 0
    return stats


def _run_ending(stats: dict[date, DayStat], end: date, ok: Callable[[DayStat], bool]) -> int:
    n, d = 0, end
    while d in stats and ok(stats[d]):
        n += 1
        d -= timedelta(days=1)
    return n


def _streak_challenge(stats, today, ok, target):
    """Chuỗi liên tiếp: tiến độ tính tới hôm nay (hôm nay chưa làm thì tính tới hôm qua); huy hiệu = lần đầu đạt chuỗi."""
    current = _run_ending(stats, today, ok) or _run_ending(stats, today - timedelta(days=1), ok)
    earned, run, prev = None, 0, None
    for d in sorted(stats):
        if ok(stats[d]):
            run = run + 1 if prev is not None and d - prev == timedelta(days=1) else 1
            prev = d
            if run >= target and earned is None:
                earned = d
        else:
            run, prev = 0, None
    return min(current, target), current >= target, earned


def _window_challenge(stats, today, ok, target, window):
    """Đạt `target` ngày trong `window` ngày gần nhất."""
    days = [today - timedelta(days=i) for i in range(window)]
    current = sum(1 for d in days if d in stats and ok(stats[d]))
    earned = None
    for end in sorted(stats):
        if sum(1 for i in range(window) if (end - timedelta(days=i)) in stats and ok(stats[end - timedelta(days=i)])) >= target:
            earned = end
            break
    return min(current, target), current >= target, earned


def _total_challenge(stats, value: Callable[[DayStat], int], target):
    total, earned = 0, None
    for d in sorted(stats):
        total += value(stats[d])
        if total >= target and earned is None:
            earned = d
    return min(total, target), total >= target, earned


def get_challenges(session: Session, user_id: int) -> ChallengesOut:
    today = get_vn_today()
    stats = _daily_stats(session, user_id)
    defs = [
        ("breakfast7", "Bữa sáng đều đặn", "Chụp món bữa sáng 7 ngày liên tiếp", "sunrise",
         _streak_challenge(stats, today, lambda s: s.breakfast, 7), 7),
        ("veg5", "Rau mỗi ngày", "Ăn món rau trong thực đơn 5/7 ngày gần nhất", "salad",
         _window_challenge(stats, today, lambda s: s.veg, 5, 7), 5),
        ("perfect7", "Tuần hoàn hảo", "Chụp đủ món trong thực đơn 7 ngày liên tiếp", "trophy",
         _streak_challenge(stats, today, lambda s: s.full, 7), 7),
        ("plan21", "Theo thực đơn 21/30", "Chụp đủ món 21 ngày trong 30 ngày gần nhất", "calendar",
         _window_challenge(stats, today, lambda s: s.full, 21, 30), 21),
        ("collector50", "Nhà sưu tầm món ngon", "Chụp tổng cộng 50 món", "camera",
         _total_challenge(stats, lambda s: len(s.ticked), 50), 50),
        ("collector200", "Đầu bếp nhiếp ảnh", "Chụp tổng cộng 200 món", "award",
         _total_challenge(stats, lambda s: len(s.ticked), 200), 200),
        ("notes20", "Cây bút chăm chỉ", "Viết 20 ghi chú khi chụp món", "pen",
         _total_challenge(stats, lambda s: s.notes, 20), 20),
    ]
    challenges = [
        ChallengeOut(id=cid, title=title, description=desc, icon=icon, progress=res[0], target=target,
                     completed=res[1], badge_earned_on=res[2])
        for cid, title, desc, icon, res, target in defs
    ]
    return ChallengesOut(today=today, challenges=challenges, badges_earned=sum(1 for c in challenges if c.badge_earned_on))
