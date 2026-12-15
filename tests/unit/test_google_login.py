"""Kiểm thử đăng nhập Google (ID token được xác minh, liên kết tài khoản) và nhật ký đăng nhập."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from src.backend.core.config import settings
from src.backend.main import app
from src.backend.models.database import get_session
from src.backend.models.schema import AuthIdentity, LoginEvent, User
from src.backend.services import login_service
from src.backend.services.auth_service import hash_password, verify_password
from src.backend.services.login_service import (
    GoogleLoginError,
    account_security,
    login_with_google,
    verify_google_id_token,
)

ORIGIN = {"Origin": "http://localhost:5173", "User-Agent": "Mozilla/5.0 (Linux; Android 14; wv) Chrome/120"}
CLIENT_ID = "123-web.apps.googleusercontent.com"


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=1, username="lan", email="lan@example.com", password_hash=hash_password("MatKhau123")))
        s.commit()
        yield s


@pytest.fixture()
def client(db, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_IDS", CLIENT_ID)
    app.dependency_overrides[get_session] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _fake_google(monkeypatch, claims):
    calls = {}

    def fake_verify(token, request, audience=None):
        calls["audience"] = audience
        if token == "bad-token-xxxxxxxxxxxxxxx":
            raise ValueError("Wrong signature")
        return claims

    from google.oauth2 import id_token

    monkeypatch.setattr(id_token, "verify_oauth2_token", fake_verify)
    return calls


def test_disabled_without_client_id(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_IDS", "")
    with pytest.raises(GoogleLoginError, match="chưa được cấu hình"):
        verify_google_id_token("x" * 30)


def test_rejects_unverified_email_and_wrong_issuer(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_IDS", CLIENT_ID)
    _fake_google(monkeypatch, {"iss": "accounts.google.com", "sub": "1", "email": "a@x.com", "email_verified": False})
    with pytest.raises(GoogleLoginError, match="chưa được xác minh"):
        verify_google_id_token("x" * 30)
    _fake_google(monkeypatch, {"iss": "evil.com", "sub": "1", "email": "a@x.com", "email_verified": True})
    with pytest.raises(GoogleLoginError):
        verify_google_id_token("x" * 30)


def test_new_google_user_then_same_identity_logs_in(db):
    claims = {"sub": "g-42", "email": "Minh.Tran@gmail.com", "name": "Minh Trần"}
    user, created = login_with_google(db, claims)
    assert created and user.email == "minh.tran@gmail.com" and user.username == "minhtran" and user.full_name == "Minh Trần"
    assert not verify_password("", user.password_hash)  # không có mật khẩu dùng được
    again, created2 = login_with_google(db, claims)
    assert again.id == user.id and not created2
    assert len(db.exec(select(AuthIdentity)).all()) == 1
    assert account_security(db, user).has_password is False


def test_links_existing_account_with_same_email(db):
    user, created = login_with_google(db, {"sub": "g-7", "email": "LAN@example.com"})
    assert user.id == 1 and not created
    assert account_security(db, user).has_password is True  # tài khoản cũ vẫn đăng nhập bằng mật khẩu được


def test_google_endpoint_sets_cookie_and_records_history(client, db, monkeypatch):
    calls = _fake_google(monkeypatch, {"iss": "https://accounts.google.com", "sub": "g-9", "email": "new@gmail.com", "email_verified": True})
    assert client.get("/api/v1/auth/google/config").json() == {"enabled": True}
    res = client.post("/api/v1/auth/google", json={"id_token": "good-token-xxxxxxxxxxxxxxx"}, headers=ORIGIN)
    assert res.status_code == 200 and res.json()["has_goal"] is False
    assert calls["audience"] == [CLIENT_ID]
    assert "access_token" in res.cookies and "access_token" not in res.json()

    bad = client.post("/api/v1/auth/google", json={"id_token": "bad-token-xxxxxxxxxxxxxxx"}, headers=ORIGIN)
    assert bad.status_code == 401
    evil = {"Origin": "https://evil.example"}
    assert client.post("/api/v1/auth/google", json={"id_token": "good-token-xxxxxxxxxxxxxxx"}, headers=evil).status_code == 403  # CSRF

    sec = client.get("/api/v1/auth/security").json()
    assert sec["identities"][0]["provider"] == "google" and sec["has_password"] is False
    assert sec["events"][0]["method"] == "google" and sec["events"][0]["success"] and sec["events"][0]["device"] == "Android (ứng dụng)"
    assert db.exec(select(LoginEvent).where(LoginEvent.success == False)).one().reason == "token_khong_hop_le"  # noqa: E712


def test_password_login_records_success_and_failure(client, db):
    assert client.post("/api/v1/auth/login", json={"username_or_email": "lan@example.com", "password": "sai"}, headers=ORIGIN).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username_or_email": "lan@example.com", "password": "MatKhau123"}, headers=ORIGIN).status_code == 200
    events = db.exec(select(LoginEvent).where(LoginEvent.user_id == 1).order_by(LoginEvent.id)).all()
    assert [(e.method, e.success, e.reason) for e in events] == [("password", False, "sai_thong_tin"), ("password", True, None)]
    assert all("MatKhau" not in (e.reason or "") for e in events)
    assert login_service._device(ORIGIN["User-Agent"]) == "Android (ứng dụng)"


def test_admin_sees_login_events_and_regular_user_cannot(client, db):
    client.post("/api/v1/auth/login", json={"username_or_email": "lan@example.com", "password": "sai"}, headers=ORIGIN)
    client.post("/api/v1/auth/login", json={"username_or_email": "lan@example.com", "password": "MatKhau123"}, headers=ORIGIN)
    assert client.get("/api/v1/admin/login-events").status_code == 403  # lan không phải quản trị viên
    db.add(User(id=2, username="admin", email="admin@example.com", password_hash=hash_password("Admin12345"), is_admin=True))
    db.commit()
    client.post("/api/v1/auth/login", json={"username_or_email": "admin@example.com", "password": "Admin12345"}, headers=ORIGIN)
    data = client.get("/api/v1/admin/login-events").json()
    assert data["total"] == 3 and data["failed_24h"] == 1
    assert data["items"][-1]["email"] == "lan@example.com" and data["items"][-1]["reason"] == "sai_thong_tin"
    failed = client.get("/api/v1/admin/login-events", params={"success": "false"}).json()
    assert [e["success"] for e in failed["items"]] == [False]
