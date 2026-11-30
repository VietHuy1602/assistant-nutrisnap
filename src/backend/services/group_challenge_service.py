"""
src/backend/services/group_challenge_service.py
Thử thách nhóm 7 ngày giữa bạn đồng hành (2–5 người).

- "Mỗi người chụp món 5/7 ngày": nhóm hoàn thành khi MỌI thành viên đạt 5 ngày có tick món.
- "Cả nhóm chụp 100 món": cộng dồn số món đã chụp của cả nhóm.
Quyền riêng tư: thành viên chỉ thấy tên hiển thị và các con số tiến độ (số ngày, số món).
"""

from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel
from sqlmodel import Session, col, func, select

from src.backend.models.schema import (
    BuddyLink,
    GroupChallenge,
    GroupChallengeMember,
    MealChecklistEntry,
    User,
    get_vn_today,
)

GROUP_KINDS: dict[str, dict] = {
    "active_days": {"title": "Mỗi người chụp món 5/7 ngày", "target": 5, "unit": "ngày", "team": False},
    "team_dishes": {"title": "Cả nhóm chụp 100 món", "target": 100, "unit": "món", "team": True},
}
MAX_OTHERS = 4
MAX_ACTIVE_GROUPS = 3
DURATION_DAYS = 7


class GroupMemberOut(BaseModel):
    name: str
    is_me: bool
    value: int
    done: bool


class GroupChallengeOut(BaseModel):
    id: int
    kind: str
    title: str
    target: int
    unit: str
    team: bool
    start_date: date
    end_date: date
    days_left: int
    team_value: int
    completed: bool
    active: bool
    members: list[GroupMemberOut]


def _display(user: User) -> str:
    return (user.full_name or user.username or "Bạn đồng hành").strip()[:40]


def _are_buddies(session: Session, a: int, b: int) -> bool:
    low, high = sorted((a, b))
    return session.exec(select(BuddyLink).where(BuddyLink.user_low_id == low, BuddyLink.user_high_id == high)).first() is not None


def _member_value(session: Session, kind: str, user_id: int, start: date, end: date) -> int:
    q = select(MealChecklistEntry.entry_date if kind == "active_days" else MealChecklistEntry.id).where(
        MealChecklistEntry.user_id == user_id, MealChecklistEntry.entry_date >= start, MealChecklistEntry.entry_date <= end
    )
    rows = session.exec(q).all()
    return len(set(rows)) if kind == "active_days" else len(rows)


def _to_out(session: Session, ch: GroupChallenge, me: int, today: date) -> GroupChallengeOut:
    cfg = GROUP_KINDS[ch.kind]
    until = min(ch.end_date, today)
    members: list[GroupMemberOut] = []
    rows = session.exec(
        select(GroupChallengeMember).where(GroupChallengeMember.challenge_id == ch.id, GroupChallengeMember.left == False)  # noqa: E712
        .order_by(GroupChallengeMember.joined_at)
    ).all()
    for m in rows:
        user = session.get(User, m.user_id)
        if user is None:
            continue
        value = _member_value(session, ch.kind, m.user_id, ch.start_date, until) if until >= ch.start_date else 0
        members.append(GroupMemberOut(name=_display(user), is_me=m.user_id == me, value=value,
                                      done=(not cfg["team"]) and value >= ch.target))
    team_value = sum(m.value for m in members)
    completed = team_value >= ch.target if cfg["team"] else bool(members) and all(m.done for m in members)
    return GroupChallengeOut(
        id=ch.id or 0, kind=ch.kind, title=cfg["title"], target=ch.target, unit=cfg["unit"], team=cfg["team"],
        start_date=ch.start_date, end_date=ch.end_date, days_left=max((ch.end_date - today).days, 0),
        team_value=team_value, completed=completed, active=ch.end_date >= today, members=members,
    )


def list_groups(session: Session, user_id: int) -> list[GroupChallengeOut]:
    today = get_vn_today()
    ids = session.exec(
        select(GroupChallengeMember.challenge_id).where(GroupChallengeMember.user_id == user_id, GroupChallengeMember.left == False)  # noqa: E712
    ).all()
    if not ids:
        return []
    groups = session.exec(
        select(GroupChallenge).where(col(GroupChallenge.id).in_(ids), GroupChallenge.end_date >= today - timedelta(days=14))
        .order_by(GroupChallenge.end_date.desc())  # type: ignore[attr-defined]
    ).all()
    out = [_to_out(session, g, user_id, today) for g in groups]
    return sorted(out, key=lambda g: (not g.active, -g.end_date.toordinal()))


def _active_count(session: Session, user_id: int, today: date) -> int:
    return session.exec(
        select(func.count(GroupChallengeMember.id))
        .join(GroupChallenge, GroupChallenge.id == GroupChallengeMember.challenge_id)
        .where(GroupChallengeMember.user_id == user_id, GroupChallengeMember.left == False, GroupChallenge.end_date >= today)  # noqa: E712
    ).one()


def create_group(session: Session, user_id: int, kind: str, link_ids: list[int]) -> list[GroupChallengeOut]:
    if kind not in GROUP_KINDS:
        raise ValueError("Loại thử thách không hợp lệ.")
    link_ids = list(dict.fromkeys(link_ids))
    if not 1 <= len(link_ids) <= MAX_OTHERS:
        raise ValueError(f"Chọn từ 1 đến {MAX_OTHERS} bạn đồng hành.")
    others: list[int] = []
    for lid in link_ids:
        link = session.get(BuddyLink, lid)
        if link is None or user_id not in (link.user_low_id, link.user_high_id):
            raise ValueError("Chỉ mời được người đang là bạn đồng hành của bạn.")
        others.append(link.user_high_id if link.user_low_id == user_id else link.user_low_id)
    today = get_vn_today()
    from src.backend.services.rewards_service import max_active_groups, user_level

    for uid in [user_id, *others]:
        limit = max_active_groups(user_level(session, uid)[0])  # cấp 4 trở lên: 5 thử thách cùng lúc
        if _active_count(session, uid, today) >= limit:
            raise ValueError(f"Mỗi người tham gia tối đa {limit} thử thách nhóm cùng lúc (tùy cấp độ).")
    ch = GroupChallenge(creator_id=user_id, kind=kind, target=GROUP_KINDS[kind]["target"], start_date=today,
                        end_date=today + timedelta(days=DURATION_DAYS - 1))
    session.add(ch)
    session.flush()
    for uid in [user_id, *others]:
        session.add(GroupChallengeMember(challenge_id=ch.id or 0, user_id=uid))
    session.commit()
    return list_groups(session, user_id)


def leave_group(session: Session, user_id: int, challenge_id: int) -> list[GroupChallengeOut]:
    row = session.exec(
        select(GroupChallengeMember).where(GroupChallengeMember.challenge_id == challenge_id, GroupChallengeMember.user_id == user_id)
    ).first()
    if row is None:
        raise LookupError("Bạn không ở trong thử thách này.")
    row.left = True
    session.add(row)
    session.commit()
    return list_groups(session, user_id)
