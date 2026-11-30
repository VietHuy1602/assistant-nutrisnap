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
from sqlmodel import Session, col, func, or_, select

from src.backend.models.schema import (
    BuddyCheer,
    BuddyCode,
    BuddyLink,
    BuddyMessage,
    MealChecklistEntry,
    User,
    get_vn_today,
)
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
    unread_messages: int = 0  # tin nhắn chưa đọc từ người này
    last_message: str | None = None  # xem trước tin nhắn gần nhất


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
    unread_messages: int = 0
    cheer_options: dict[str, str] = CHEERS


class MessageOut(BaseModel):
    id: int
    is_me: bool
    body: str
    created_at: str


class ChatOut(BaseModel):
    link_id: int
    name: str
    messages: list[MessageOut]


class UnreadOut(BaseModel):
    cheers: int
    messages: int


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
            unread_messages=_unread_in_link(session, user_id, link.id or 0),
            last_message=_last_message(session, link.id or 0),
        ))
    cheers = _received_cheers(session, user_id, today)
    return BuddiesOut(my_code=get_or_create_code(session, user_id), buddies=out, cheers=cheers,
                      unread_cheers=sum(1 for c in cheers if not c.read),
                      unread_messages=sum(b.unread_messages for b in out))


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
    # Xóa luôn cuộc trò chuyện (không phụ thuộc ON DELETE CASCADE của từng loại CSDL)
    for m in session.exec(select(BuddyMessage).where(BuddyMessage.link_id == link_id)).all():
        session.delete(m)
    session.delete(link)
    session.commit()
    return True


# ---------------------------------------------------------------------------
# Trò chuyện giữa hai bạn đồng hành
# ---------------------------------------------------------------------------
MAX_MESSAGE_LEN = 500
CHAT_PAGE = 100


def _unread_in_link(session: Session, user_id: int, link_id: int) -> int:
    return session.exec(
        select(func.count(BuddyMessage.id)).where(
            BuddyMessage.link_id == link_id, BuddyMessage.from_user_id != user_id, BuddyMessage.read == False  # noqa: E712
        )
    ).one()


def _last_message(session: Session, link_id: int) -> str | None:
    row = session.exec(
        select(BuddyMessage.body).where(BuddyMessage.link_id == link_id).order_by(col(BuddyMessage.id).desc()).limit(1)
    ).first()
    return row[:80] if row else None


def unread_counts(session: Session, user_id: int) -> UnreadOut:
    link_ids = [lk.id for lk in _links(session, user_id)]
    messages = 0
    if link_ids:
        messages = session.exec(
            select(func.count(BuddyMessage.id)).where(
                col(BuddyMessage.link_id).in_(link_ids), BuddyMessage.from_user_id != user_id, BuddyMessage.read == False  # noqa: E712
            )
        ).one()
    cheers = session.exec(
        select(func.count(BuddyCheer.id)).where(BuddyCheer.to_user_id == user_id, BuddyCheer.read == False)  # noqa: E712
    ).one()
    return UnreadOut(cheers=cheers, messages=messages)


def get_chat(session: Session, user_id: int, link_id: int, after_id: int | None = None) -> ChatOut:
    """Tin nhắn của một cuộc trò chuyện (mới nhất ở cuối); đánh dấu đã đọc các tin của người kia."""
    other_id = _other_in_link(session, user_id, link_id)
    other = session.get(User, other_id) if other_id else None
    if other is None:
        raise LookupError("Không tìm thấy bạn đồng hành này.")
    q = select(BuddyMessage).where(BuddyMessage.link_id == link_id)
    if after_id:
        q = q.where(BuddyMessage.id > after_id)
    rows = list(session.exec(q.order_by(col(BuddyMessage.id).desc()).limit(CHAT_PAGE)).all())[::-1]
    changed = False
    for m in rows:
        if m.from_user_id != user_id and not m.read:
            m.read = True
            session.add(m)
            changed = True
    if changed:
        session.commit()
    return ChatOut(
        link_id=link_id, name=_display_name(other),
        messages=[MessageOut(id=m.id or 0, is_me=m.from_user_id == user_id, body=m.body, created_at=m.created_at.isoformat()) for m in rows],
    )


def send_message(session: Session, user_id: int, link_id: int, body: str) -> ChatOut:
    if _other_in_link(session, user_id, link_id) is None:
        raise LookupError("Không tìm thấy bạn đồng hành này.")
    # gọn khoảng trắng trong từng dòng, bỏ dòng trống
    text = "\n".join(line for line in (" ".join(raw.split()) for raw in (body or "").splitlines()) if line)
    if not text:
        raise ValueError("Tin nhắn trống.")
    if len(text) > MAX_MESSAGE_LEN:
        raise ValueError(f"Tin nhắn tối đa {MAX_MESSAGE_LEN} ký tự.")
    session.add(BuddyMessage(link_id=link_id, from_user_id=user_id, body=text))
    session.commit()
    return get_chat(session, user_id, link_id)
