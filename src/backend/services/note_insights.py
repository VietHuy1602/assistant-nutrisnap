"""
src/backend/services/note_insights.py
Đọc ghi chú người dùng viết khi chụp món (30 ngày gần nhất) để điều chỉnh thực đơn lần sau:
- Món bị chê nhiều lần (không thích / dở / quá mặn / nhiều dầu mỡ) -> không gợi ý lại.
- Món hay "ăn một nửa / không hết"                               -> giảm khẩu phần 25%.
- Món được khen nhiều lần                                         -> ưu tiên gợi ý.
Dựa trên quy tắc từ khóa (không cần gọi AI), kết quả hiển thị lại cho người dùng để minh bạch.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import defer
from sqlmodel import Session, select

from src.backend.models.schema import MealChecklistEntry, get_vn_today
from src.backend.services.recap_service import is_positive, norm

WINDOW_DAYS = 30
MIN_HITS = 2
PORTION_FACTOR = 0.75

CATEGORIES: dict[str, tuple[str, ...]] = {
    "disliked": ("khong thich", "khong ngon", "do te", "an do", "chan", "khong hop"),
    "salty": ("man",),
    "oily": ("dau mo", "nhieu dau", "beo", "ngay"),
    "half": ("mot nua", "nua phan", "khong het", "bo do", "an it", "con thua", "nhieu qua", "qua nhieu"),
}
LABEL = {
    "disliked": "không thích",
    "salty": "hơi mặn",
    "oily": "nhiều dầu mỡ",
    "half": "ăn không hết",
    "liked": "ngon / thích",
}


def classify_note(note: str | None) -> set[str]:
    n = f" {norm(note or '')} "
    found = {cat for cat, words in CATEGORIES.items() if any(f" {w} " in n or (len(w) > 4 and w in n) for w in words)}
    if is_positive(note) and "disliked" not in found:
        found.add("liked")
    return found


class NoteInsight(BaseModel):
    food_id: int
    food_name: str
    kind: str  # avoid | smaller | prefer
    reason: str  # nhãn tiếng Việt của loại ghi chú
    count: int
    message: str


def note_feedback(session: Session, user_id: int) -> dict[str, Any]:
    """Tập món cần tránh / ưu tiên và hệ số khẩu phần cho bộ lập thực đơn."""
    since = get_vn_today() - timedelta(days=WINDOW_DAYS)
    rows = session.exec(
        select(MealChecklistEntry).options(defer(MealChecklistEntry.photo)).where(
            MealChecklistEntry.user_id == user_id,
            MealChecklistEntry.entry_date >= since,
            MealChecklistEntry.note.is_not(None),  # type: ignore[union-attr]
        )
    ).all()
    counts: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    names: dict[int, str] = {}
    for e in rows:
        names[e.food_id] = e.food_name
        for cat in classify_note(e.note):
            counts[e.food_id][cat] += 1

    avoid: set[int] = set()
    prefer: set[int] = set()
    portion: dict[int, float] = {}
    insights: list[NoteInsight] = []
    for fid, c in counts.items():
        name = names[fid]
        bad = max(("disliked", "salty", "oily"), key=lambda k: c.get(k, 0))
        if c.get(bad, 0) >= MIN_HITS and c.get(bad, 0) > c.get("liked", 0):
            avoid.add(fid)
            insights.append(NoteInsight(
                food_id=fid, food_name=name, kind="avoid", reason=LABEL[bad], count=c[bad],
                message=f"Bạn ghi “{LABEL[bad]}” {c[bad]} lần với {name} → thực đơn tới sẽ không gợi ý món này.",
            ))
            continue
        if c.get("half", 0) >= MIN_HITS:
            portion[fid] = PORTION_FACTOR
            insights.append(NoteInsight(
                food_id=fid, food_name=name, kind="smaller", reason=LABEL["half"], count=c["half"],
                message=f"Bạn ghi “{LABEL['half']}” {c['half']} lần với {name} → lần sau khẩu phần giảm 25%.",
            ))
        if c.get("liked", 0) >= MIN_HITS:
            prefer.add(fid)
            insights.append(NoteInsight(
                food_id=fid, food_name=name, kind="prefer", reason=LABEL["liked"], count=c["liked"],
                message=f"Bạn khen {name} {c['liked']} lần → món này sẽ được gợi ý thường hơn.",
            ))
    order = {"avoid": 0, "smaller": 1, "prefer": 2}
    insights.sort(key=lambda i: (order[i.kind], -i.count, i.food_name))
    return {"avoid": avoid, "prefer": prefer, "portion": portion, "insights": insights}
