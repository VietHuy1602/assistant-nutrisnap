"""
src/backend/core/crypto.py
Mã hóa nội dung tin nhắn khi lưu CSDL (encryption at rest) bằng AES-256-GCM.

- Khóa 256-bit suy ra bằng HKDF-SHA256 từ CHAT_ENCRYPTION_KEY (production bắt buộc có),
  dev/test để trống thì suy ra từ JWT_SECRET_KEY với "info" riêng nên không trùng khóa JWT.
- Mỗi giá trị có nonce ngẫu nhiên 96-bit; GCM xác thực toàn vẹn (sửa 1 byte là giải mã thất bại).
- Lưu dạng chuỗi "enc:v1:" + base64(nonce || ciphertext||tag) để biết phiên bản và nhận ra dữ liệu cũ chưa mã hóa.
- EncryptedText là kiểu cột SQLAlchemy: mã hóa khi ghi, giải mã khi đọc, code nghiệp vụ không phải đổi.
"""

from __future__ import annotations

import base64
import logging
import os
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy.types import Text, TypeDecorator

from src.backend.core.config import settings

logger = logging.getLogger(__name__)

PREFIX = "enc:v1:"
UNREADABLE = "[Không giải mã được tin nhắn này]"
_NONCE_BYTES = 12


class EncryptionKeyError(RuntimeError):
    pass


@lru_cache(maxsize=4)
def _derive_key(secret: str) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"nutrisnap-message-at-rest", info=b"aes-256-gcm/v1").derive(
        secret.encode("utf-8")
    )


def _key() -> bytes:
    secret = settings.CHAT_ENCRYPTION_KEY.strip()
    if not secret:
        if settings.APP_ENV == "production":
            raise EncryptionKeyError("Thiếu CHAT_ENCRYPTION_KEY ở production: không thể mã hóa tin nhắn.")
        secret = "dev-fallback:" + settings.JWT_SECRET_KEY
    elif len(secret) < 32:
        raise EncryptionKeyError("CHAT_ENCRYPTION_KEY phải có ít nhất 32 ký tự.")
    return _derive_key(secret)


def ensure_encryption_key() -> None:
    """Gọi lúc khởi động để fail-fast nếu cấu hình khóa sai."""
    _key()


def is_encrypted(value: str | None) -> bool:
    return isinstance(value, str) and value.startswith(PREFIX)


def encrypt_text(plain: str) -> str:
    if is_encrypted(plain):  # tránh mã hóa 2 lần
        return plain
    nonce = os.urandom(_NONCE_BYTES)
    sealed = AESGCM(_key()).encrypt(nonce, plain.encode("utf-8"), None)
    return PREFIX + base64.b64encode(nonce + sealed).decode("ascii")


def decrypt_text(stored: str) -> str:
    if not is_encrypted(stored):
        return stored  # dữ liệu cũ trước khi bật mã hóa
    try:
        raw = base64.b64decode(stored[len(PREFIX):], validate=True)
        return AESGCM(_key()).decrypt(raw[:_NONCE_BYTES], raw[_NONCE_BYTES:], None).decode("utf-8")
    except (InvalidTag, ValueError) as exc:
        logger.error("Không giải mã được tin nhắn (sai khóa hoặc dữ liệu bị sửa): %s", type(exc).__name__)
        return UNREADABLE


class EncryptedText(TypeDecorator):
    """Cột TEXT tự mã hóa khi ghi và giải mã khi đọc."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else encrypt_text(str(value))

    def process_result_value(self, value, dialect):
        return None if value is None else decrypt_text(value)
