"""
src/backend/services/login_service.py
Đăng nhập bằng Google và dữ liệu đăng nhập.

- Google: ứng dụng nhận ID token từ Google (Google Identity Services trên web, Credential Manager trên Android),
  backend xác minh chữ ký + aud (GOOGLE_CLIENT_IDS) + iss + hạn dùng bằng thư viện chính thức google-auth,
  chỉ chấp nhận email đã được Google xác minh. Liên kết theo thứ tự: tài khoản Google đã liên kết (sub) ->
  tài khoản có cùng email -> tạo tài khoản mới (mật khẩu ngẫu nhiên không dùng được để đăng nhập bằng mật khẩu).
- Nhật ký đăng nhập: mỗi lần đăng nhập (mật khẩu hoặc Google) ghi login_events gồm phương thức, thành công/thất bại,
  lý do, IP và trình duyệt. Không bao giờ lưu mật khẩu hay token.
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime
from typing import Any

from fastapi import Request
from pydantic import BaseModel
from sqlmodel import Session, col, select

from src.backend.core.config import settings
from src.backend.models.schema import AuthIdentity, LoginEvent, User, utc_now
from src.backend.services.auth_service import hash_password

GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleLoginError(ValueError):
    """ID token Google không hợp lệ hoặc đăng nhập Google chưa được bật."""


class LoginEventOut(BaseModel):
    method: str
    success: bool
    reason: str | None
    ip: str | None
    device: str | None
    created_at: datetime


class IdentityOut(BaseModel):
    provider: str
    email: str | None
    created_at: datetime
    last_login_at: datetime | None


class AccountSecurityOut(BaseModel):
    email: str
    has_password: bool  # tài khoản tạo bằng Google chưa có mật khẩu dùng được
    identities: list[IdentityOut]
    events: list[LoginEventOut]


def google_enabled() -> bool:
    return bool(settings.google_client_ids)


def verify_google_id_token(token: str) -> dict[str, Any]:
    """Xác minh ID token bằng khóa công khai của Google (google-auth). Trả về claims đã kiểm tra."""
    if not google_enabled():
        raise GoogleLoginError("Đăng nhập Google chưa được cấu hình trên máy chủ.")
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        claims = id_token.verify_oauth2_token(token, google_requests.Request(), audience=settings.google_client_ids)
    except ValueError as exc:
        raise GoogleLoginError("Phiên đăng nhập Google không hợp lệ hoặc đã hết hạn.") from exc
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleLoginError("Phiên đăng nhập Google không hợp lệ.")
    if not claims.get("email") or not claims.get("email_verified"):
        raise GoogleLoginError("Email Google chưa được xác minh.")
    return claims


def _unique_username(session: Session, email: str) -> str:
    base = re.sub(r"[^a-z0-9_]", "", email.split("@")[0].lower())[:20] or "nguoidung"
    name, n = base, 1
    while session.exec(select(User.id).where(User.username == name)).first() is not None:
        n += 1
        name = f"{base}{n}"
    return name


def login_with_google(session: Session, claims: dict[str, Any]) -> tuple[User, bool]:
    """Trả về (người dùng, có phải tài khoản mới không)."""
    sub, email = str(claims["sub"]), str(claims["email"]).lower()
    identity = session.exec(select(AuthIdentity).where(AuthIdentity.provider == "google", AuthIdentity.subject == sub)).first()
    created = False
    if identity is not None:
        user = session.get(User, identity.user_id)
        if user is None:
            raise GoogleLoginError("Tài khoản liên kết không còn tồn tại.")
    else:
        user = session.exec(select(User).where(col(User.email).ilike(email))).first()
        if user is None:
            user = User(
                username=_unique_username(session, email),
                email=email,
                password_hash=hash_password(secrets.token_urlsafe(32)),  # không ai biết: chỉ đăng nhập bằng Google
                full_name=(claims.get("name") or "")[:100] or None,
            )
            session.add(user)
            session.flush()
            created = True
        identity = AuthIdentity(user_id=user.id, provider="google", subject=sub, email=email, created_user=created)
    if not user.is_active:
        raise PermissionError("Tài khoản đã bị vô hiệu hóa")
    identity.last_login_at = utc_now()
    identity.email = email
    session.add(identity)
    session.commit()
    session.refresh(user)
    return user, created


def _client(request: Request | None) -> tuple[str | None, str | None]:
    if request is None:
        return None, None
    fwd = request.headers.get("x-forwarded-for")
    ip = (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else None)) or None
    ua = (request.headers.get("user-agent") or "")[:200] or None
    return ip, ua


def record_login(session: Session, request: Request | None, method: str, success: bool,
                 user_id: int | None = None, reason: str | None = None) -> None:
    ip, ua = _client(request)
    session.add(LoginEvent(user_id=user_id, method=method, success=success, reason=reason, ip=ip, user_agent=ua))
    session.commit()


def _device(ua: str | None) -> str | None:
    if not ua:
        return None
    if "Android" in ua:
        return "Android" + (" (ứng dụng)" if "wv)" in ua else "")
    if "iPhone" in ua or "iPad" in ua:
        return "iPhone/iPad"
    for name in ("Edg", "Chrome", "Firefox", "Safari"):
        if name in ua:
            return {"Edg": "Edge"}.get(name, name) + (" trên Windows" if "Windows" in ua else " trên Mac" if "Mac OS" in ua else "")
    return "Trình duyệt khác"


def account_security(session: Session, user: User, limit: int = 20) -> AccountSecurityOut:
    identities = session.exec(select(AuthIdentity).where(AuthIdentity.user_id == user.id)).all()
    events = session.exec(
        select(LoginEvent).where(LoginEvent.user_id == user.id).order_by(col(LoginEvent.created_at).desc()).limit(limit)
    ).all()
    return AccountSecurityOut(
        email=user.email,
        has_password=not any(i.created_user for i in identities),
        identities=[IdentityOut(provider=i.provider, email=i.email, created_at=i.created_at, last_login_at=i.last_login_at) for i in identities],
        events=[LoginEventOut(method=e.method, success=e.success, reason=e.reason, ip=e.ip, device=_device(e.user_agent),
                              created_at=e.created_at) for e in events],
    )
