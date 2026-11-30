"""Kiểm thử bạn đồng hành: mã mời, kết nối 2 chiều, giới hạn, chỉ lộ số món đã tick."""
import json
from datetime import date

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from src.backend.models.schema import MealChecklistEntry, MealPlan, User
from src.backend.services import buddy_service, diary_service
from src.backend.services.buddy_service import BuddyOut, get_or_create_code, join_by_code, list_buddies, remove_link, reset_code

TODAY = date(2026, 11, 30)


@pytest.fixture()
def session(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(buddy_service, "get_vn_today", lambda: TODAY)
    monkeypatch.setattr(diary_service, "get_vn_today", lambda: TODAY)
    with Session(engine) as s:
        for uid in range(1, 9):
            s.add(User(id=uid, username=f"u{uid}", email=f"u{uid}@example.com", password_hash="x", full_name=f"Bạn {uid}"))
        plan = {"plan": [{"date": TODAY.isoformat(), "meals": [{"meal_type": "lunch", "items": [
            {"food_id": 1, "food_name": "Cơm"}, {"food_id": 2, "food_name": "Canh"}]}]}]}
        s.add(MealPlan(user_id=2, start_date=TODAY.isoformat(), days=1, plan_json=json.dumps(plan)))
        s.add(MealChecklistEntry(user_id=2, entry_date=TODAY, meal_type="lunch", food_id=1, food_name="Cơm", note="bí mật", photo=b"x"))
        s.commit()
        yield s


def test_join_shows_only_progress_both_ways(session):
    code = get_or_create_code(session, 2)
    out = join_by_code(session, 1, code.lower())
    [b] = out.buddies
    assert (b.name, b.today_done, b.today_total, b.days_active_7) == ("Bạn 2", 1, 2, 1)
    assert set(BuddyOut.model_fields) == {"link_id", "name", "today_done", "today_total", "days_active_7", "cheered_today", "level_name"}
    assert [x.name for x in list_buddies(session, 2).buddies] == ["Bạn 1"]


def test_join_errors_and_limits(session):
    with pytest.raises(ValueError, match="không đúng"):
        join_by_code(session, 1, "ZZZZZZ")
    with pytest.raises(ValueError, match="chính bạn"):
        join_by_code(session, 1, get_or_create_code(session, 1))
    join_by_code(session, 1, get_or_create_code(session, 2))
    with pytest.raises(ValueError, match="đã là bạn"):
        join_by_code(session, 2, get_or_create_code(session, 1))
    for uid in range(3, 7):
        join_by_code(session, 1, get_or_create_code(session, uid))
    with pytest.raises(ValueError, match="tối đa"):
        join_by_code(session, 1, get_or_create_code(session, 7))


def test_reset_code_and_remove(session):
    old = get_or_create_code(session, 2)
    new = reset_code(session, 2)
    assert new != old
    with pytest.raises(ValueError):
        join_by_code(session, 1, old)
    link_id = join_by_code(session, 1, new).buddies[0].link_id
    assert remove_link(session, 3, link_id) is False
    assert remove_link(session, 2, link_id) is True
    assert list_buddies(session, 1).buddies == []


# --- Cổ vũ & thử thách nhóm -------------------------------------------------------------
from src.backend.services import group_challenge_service  # noqa: E402
from src.backend.services.buddy_service import mark_cheers_read, send_cheer  # noqa: E402
from src.backend.services.group_challenge_service import create_group, leave_group, list_groups  # noqa: E402


def test_cheer_once_per_day_and_inbox(session):
    link_id = join_by_code(session, 1, get_or_create_code(session, 2)).buddies[0].link_id
    out = send_cheer(session, 1, link_id, "proud")
    assert out.buddies[0].cheered_today is True
    with pytest.raises(ValueError, match="đã cổ vũ"):
        send_cheer(session, 1, link_id, "proud")
    with pytest.raises(ValueError):
        send_cheer(session, 2, link_id, "free text")
    inbox = list_buddies(session, 2)
    assert inbox.unread_cheers == 1 and inbox.cheers[0].from_name == "Bạn 1" and "tự hào" in inbox.cheers[0].message
    assert mark_cheers_read(session, 2).unread_cheers == 0
    with pytest.raises(LookupError):
        send_cheer(session, 3, link_id, "proud")  # không thuộc kết nối này


def test_group_challenge_progress_and_rules(session, monkeypatch):
    monkeypatch.setattr(group_challenge_service, "get_vn_today", lambda: TODAY)
    l2 = join_by_code(session, 1, get_or_create_code(session, 2)).buddies[0].link_id
    l3 = join_by_code(session, 1, get_or_create_code(session, 3)).buddies[-1].link_id
    with pytest.raises(ValueError):
        create_group(session, 1, "active_days", [])
    [g] = create_group(session, 1, "team_dishes", [l2, l3])
    assert g.team and g.target == 100 and g.days_left == 6 and [m.name for m in g.members] == ["Bạn 1", "Bạn 2", "Bạn 3"]
    # Bạn 2 đã chụp 1 món hôm nay (fixture) -> cộng vào cả nhóm, chỉ lộ con số
    assert g.team_value == 1 and next(m for m in g.members if m.name == "Bạn 2").value == 1
    assert [x.id for x in list_groups(session, 2)] == [g.id]
    # Người 3 rời nhóm
    assert list_groups(session, 3) and leave_group(session, 3, g.id) == []
    assert len(list_groups(session, 1)[0].members) == 2
    # Chỉ mời được bạn đồng hành của chính mình
    with pytest.raises(ValueError, match="bạn đồng hành"):
        create_group(session, 3, "active_days", [l2])
