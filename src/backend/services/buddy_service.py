"""
src/backend/services/buddy_service.py
Bạn đồng hành: kết nối bằng mã mời, xem tiến độ tick món của nhau để cùng giữ thói quen.

Quyền riêng tư: bạn đồng hành CHỈ thấy tên hiển thị và số món đã tick / tổng số món theo thực đơn.
Không lộ ảnh, ghi chú, calo, cân nặng hay email.
"""

from __future__ import annotations

import secrets
from datetime import date, timedelta

from pydantic import BaseModel
from sqlmodel import Session, or_, select

from src.backend.models.schema import BuddyCheer, BuddyCode, BuddyLink, MealChecklistEntry, User, get_vn_today
from src.backend.services.diary_service import get_day

MAX_BUDDIES = 5

# Lời cổ vũ có sẵn (không cho nhập tự do để tránh nội dung xấu)
CHEERS: dict[str, str] = {
    "keep_going": "Cố lên, bạn làm được mà!",
    "great_job": "Hôm nay ăn chuẩn ghê!",
    "proud": "Mình tự hào về bạn đó!",
    "together": "Cùng nhau giữ thói quen nhé!",
    "tasty": "Thực đơn nhìn ngon quá!",
}
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # bỏ ký tự dễ nhầm (0/O, 1/I)
CODE_LEN = 6


class BuddyOut(BaseModel):
    link_id: int
    name: str
    today_done: int
    today_total: int
    days_active_7: int  # số ngày có tick món trong 7 ngày gần nhất
    cheered_today: bool = False  # mình đã cổ vũ người này hôm nay
    level_name: str = ""  # cấp độ phần thưởng (không lộ dữ liệu sức khỏe)


class CheerOut(BaseModel):
    id: int
    from_name: str
    message: str
    created_at: str
    read: bool


class BuddiesOut(BaseModel):
    my_code: str
    max_buddies: int = MAX_BUDDIES
    buddies: list[BuddyOut]
    cheers: list[CheerOut] = []  # lời cổ vũ nhận được trong 7 ngày
    unread_cheers: int = 0
    cheer_options: dict[str, str] = CHEERS


def _new_code(session: Session) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))
        if not session.exec(select(BuddyCode).where(BuddyCode.code == code)).first():
            return code


def get_or_create_code(session: Session, user_id: int) -> str:
    row = session.exec(select(BuddyCode).where(BuddyCode.user_id == user_id)).first()
    if row is None:
        row = BuddyCode(user_id=user_id, code=_new_code(session))
        session.add(row)
        session.commit()
        session.refresh(row)
    return row.code


def reset_code(session: Session, user_id: int) -> str:
    row = session.exec(select(BuddyCode).where(BuddyCode.user_id == user_id)).first()
    if row is None:
        return get_or_create_code(session, user_id)
    row.code = _new_code(session)
    session.add(row)
    session.commit()
    return row.code


def _links(session: Session, user_id: int) -> list[BuddyLink]:
    return list(session.exec(
        select(BuddyLink).where(or_(BuddyLink.user_low_id == user_id, BuddyLink.user_high_id == user_id)).order_by(BuddyLink.created_at)
    ).all())


def _display_name(user: User) -> str:
    return (user.full_name or user.username or "Bạn đồng hành").strip()[:40]


def _active_days(session: Session, user_id: int, today: date) -> int:
    rows = session.exec(
        select(MealChecklistEntry.entry_date).where(
            MealChecklistEntry.user_id == user_id,
            MealChecklistEntry.entry_date > today - timedelta(days=7),
            MealChecklistEntry.entry_date <= today,
        )
    ).all()
    return len(set(rows))


def list_buddies(session: Session, user_id: int) -> BuddiesOut:
    today = get_vn_today()
    out: list[BuddyOut] = []
    for link in _links(session, user_id):
        other_id = link.user_high_id if link.user_low_id == user_id else link.user_low_id
        other = session.get(User, other_id)
        if other is None or not other.is_active:
            continue
        day = get_day(session, other_id, today)
        cheered = session.exec(select(BuddyCheer).where(
            BuddyCheer.from_user_id == user_id, BuddyCheer.to_user_id == other_id, BuddyCheer.cheer_date == today
        )).first() is not None
        out.append(BuddyOut(
            link_id=link.id or 0, name=_display_name(other), today_done=day.done, today_total=day.total,
            days_active_7=_active_days(session, other_id, today), cheered_today=cheered,
            level_name=_level_name(session, other_id),
        ))
    cheers = _received_cheers(session, user_id, today)
    return BuddiesOut(my_code=get_or_create_code(session, user_id), buddies=out, cheers=cheers,
                      unread_cheers=sum(1 for c in cheers if not c.read))


def _level_name(session: Session, user_id: int) -> str:
    from src.backend.services.rewards_service import user_level

    return user_level(session, user_id)[1]


def _other_in_link(session: Session, user_id: int, link_id: int) -> int | None:
    link = session.get(BuddyLink, link_id)
    if link is None or user_id not in (link.user_low_id, link.user_high_id):
        return None
    return link.user_high_id if link.user_low_id == user_id else link.user_low_id


def _received_cheers(session: Session, user_id: int, today: date) -> list[CheerOut]:
    rows = session.exec(
        select(BuddyCheer).where(BuddyCheer.to_user_id == user_id, BuddyCheer.cheer_date > today - timedelta(days=7))
        .order_by(BuddyCheer.created_at.desc())  # type: ignore[attr-defined]
    ).all()
    out: list[CheerOut] = []
    for c in rows[:20]:
        sender = session.get(User, c.from_user_id)
        # Chỉ hiện lời cổ vũ của người vẫn còn là bạn đồng hành
        low, high = sorted((user_id, c.from_user_id))
        still = session.exec(select(BuddyLink).where(BuddyLink.user_low_id == low, BuddyLink.user_high_id == high)).first()
        if sender is None or still is None:
            continue
        out.append(CheerOut(id=c.id or 0, from_name=_display_name(sender), message=CHEERS.get(c.kind, CHEERS["keep_going"]),
                            created_at=c.created_at.isoformat(), read=c.read))
    return out


def send_cheer(session: Session, user_id: int, link_id: int, kind: str) -> BuddiesOut:
    if kind not in CHEERS:
        raise ValueError("Lời cổ vũ không hợp lệ.")
    other_id = _other_in_link(session, user_id, link_id)
    if other_id is None:
        raise LookupError("Không tìm thấy bạn đồng hành này.")
    today = get_vn_today()
    exists = session.exec(select(BuddyCheer).where(
        BuddyCheer.from_user_id == user_id, BuddyCheer.to_user_id == other_id, BuddyCheer.cheer_date == today
    )).first()
    if exists:
        raise ValueError("Hôm nay bạn đã cổ vũ người này rồi.")
    session.add(BuddyCheer(from_user_id=user_id, to_user_id=other_id, kind=kind, cheer_date=today))
    session.commit()
    return list_buddies(session, user_id)


def mark_cheers_read(session: Session, user_id: int) -> BuddiesOut:
    for c in session.exec(select(BuddyCheer).where(BuddyCheer.to_user_id == user_id, BuddyCheer.read == False)).all():  # noqa: E712
        c.read = True
        session.add(c)
    session.commit()
    return list_buddies(session, user_id)


def join_by_code(session: Session, user_id: int, code: str) -> BuddiesOut:
    code = (code or "").strip().upper().replace(" ", "")
    row = session.exec(select(BuddyCode).where(BuddyCode.code == code)).first()
    if row is None:
        raise ValueError("Mã mời không đúng hoặc đã được đổi.")
    if row.user_id == user_id:
        raise ValueError("Đây là mã của chính bạn.")
    low, high = sorted((user_id, row.user_id))
    if session.exec(select(BuddyLink).where(BuddyLink.user_low_id == low, BuddyLink.user_high_id == high)).first():
        raise ValueError("Hai bạn đã là bạn đồng hành.")
    if len(_links(session, user_id)) >= MAX_BUDDIES or len(_links(session, row.user_id)) >= MAX_BUDDIES:
        raise ValueError(f"Mỗi người tối đa {MAX_BUDDIES} bạn đồng hành.")
    session.add(BuddyLink(user_low_id=low, user_high_id=high))
    session.commit()
    return list_buddies(session, user_id)


def remove_link(session: Session, user_id: int, link_id: int) -> bool:
    link = session.get(BuddyLink, link_id)
    if link is None or user_id not in (link.user_low_id, link.user_high_id):
        return False
    session.delete(link)
    session.commit()
    return True
