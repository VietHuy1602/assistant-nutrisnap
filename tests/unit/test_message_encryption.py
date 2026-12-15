"""Kiểm thử mã hóa tin nhắn khi lưu CSDL (AES-256-GCM): CSDL không chứa bản rõ, app vẫn đọc bình thường."""
import base64
import json
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from src.backend.core import crypto
from src.backend.core.config import settings
from src.backend.models.schema import BuddyLink, BuddyMessage, ChatMessage, ChatSession, PendingAction, User, utc_now
from src.backend.services import buddy_service
from src.backend.services.assistant_tools import get_chat_history, save_chat_message

SECRET = "Hôm nay tôi ăn 2 bát phở bò và thấy hơi mệt"


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=1, username="lan", email="lan@example.com", password_hash="x"))
        s.add(User(id=2, username="minh", email="minh@example.com", password_hash="x"))
        s.commit()
        yield s


def _raw(db, sql):
    return [r[0] for r in db.connection().execute(text(sql)).all()]


def test_roundtrip_random_nonce_and_prefix():
    a, b = crypto.encrypt_text(SECRET), crypto.encrypt_text(SECRET)
    assert a.startswith("enc:v1:") and a != b  # nonce ngẫu nhiên: cùng nội dung ra bản mã khác nhau
    assert SECRET not in a and crypto.decrypt_text(a) == SECRET == crypto.decrypt_text(b)
    assert crypto.encrypt_text(a) == a  # không mã hóa 2 lần
    assert crypto.decrypt_text("tin cũ chưa mã hóa") == "tin cũ chưa mã hóa"


def test_tampered_or_wrong_key_does_not_crash(monkeypatch):
    sealed = crypto.encrypt_text(SECRET)
    raw = bytearray(base64.b64decode(sealed[len(crypto.PREFIX):]))
    raw[-1] ^= 1
    assert crypto.decrypt_text(crypto.PREFIX + base64.b64encode(bytes(raw)).decode()) == crypto.UNREADABLE
    monkeypatch.setattr(settings, "CHAT_ENCRYPTION_KEY", "another_key_that_is_definitely_32_chars_long")
    assert crypto.decrypt_text(sealed) == crypto.UNREADABLE


def test_production_requires_key(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "CHAT_ENCRYPTION_KEY", "")
    with pytest.raises(crypto.EncryptionKeyError):
        crypto.ensure_encryption_key()
    monkeypatch.setattr(settings, "CHAT_ENCRYPTION_KEY", "short")
    with pytest.raises(crypto.EncryptionKeyError):
        crypto.encrypt_text("x")


def test_ai_chat_stored_encrypted_but_history_readable(db):
    db.add(ChatSession(id=7, user_id=1))
    db.commit()
    save_chat_message(db, 1, 7, "user", SECRET)
    save_chat_message(db, 1, 7, "assistant", "Bạn nên uống thêm nước nhé.")
    stored = _raw(db, "SELECT content FROM chat_messages")
    assert all(v.startswith("enc:v1:") for v in stored) and not any("phở" in v or "nước" in v for v in stored)
    db.expire_all()
    assert [m.content for m in get_chat_history(db, 1, 7)] == [SECRET, "Bạn nên uống thêm nước nhé."]


def test_pending_action_payload_encrypted(db):
    payload = json.dumps({"food_name": "Phở bò", "grams": 350}, ensure_ascii=False)
    db.add(PendingAction(id="p1", user_id=1, payload=payload, expires_at=utc_now() + timedelta(minutes=10)))
    db.commit()
    assert "Phở" not in _raw(db, "SELECT payload FROM pending_actions")[0]
    db.expire_all()
    assert json.loads(db.get(PendingAction, "p1").payload)["grams"] == 350


def test_buddy_messages_encrypted_and_preview_works(db):
    db.add(BuddyLink(id=3, user_low_id=1, user_high_id=2))
    db.commit()
    long_text = "Cố lên nhé! " * 41  # ~490 ký tự: bản mã dài hơn 500 vẫn lưu được
    buddy_service.send_message(db, 1, 3, long_text.strip())
    buddy_service.send_message(db, 2, 3, SECRET)
    stored = _raw(db, "SELECT body FROM buddy_messages")
    assert all(v.startswith("enc:v1:") for v in stored) and max(map(len, stored)) > 500
    assert not any("Cố lên" in v or "phở" in v for v in stored)
    db.expire_all()
    chat = buddy_service.get_chat(db, 1, 3)
    assert [m.body for m in chat.messages] == [long_text.strip(), SECRET]
    assert buddy_service._last_message(db, 3) == SECRET[:80]  # select(BuddyMessage.body) cũng được giải mã


def test_legacy_plaintext_rows_still_readable(db):
    db.add(ChatSession(id=9, user_id=1))
    db.commit()
    db.connection().execute(text("INSERT INTO chat_messages (session_id, sender_role, content, created_at) VALUES (9, 'user', 'tin cũ', '2026-01-01')"))
    db.commit()
    assert db.exec(select(ChatMessage)).one().content == "tin cũ"
