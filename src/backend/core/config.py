"""
src/backend/core/config.py
Quản lý cấu hình bảo mật và biến môi trường thông qua pydantic-settings.
Thực thi chính sách Fail-fast: ứng dụng không thể khởi động nếu thiếu JWT_SECRET_KEY
hoặc JWT_SECRET_KEY có độ dài nhỏ hơn 32 ký tự.
"""

from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Cấu hình bảo mật và dịch vụ cho NutriSnap."""

    # JWT_SECRET_KEY bắt buộc, fail-fast nếu thiếu hoặc < 32 ký tự, không hard-code mặc định
    JWT_SECRET_KEY: str = Field(
        ...,
        validation_alias=AliasChoices("JWT_SECRET_KEY", "SECRET_KEY"),
        description="Khóa bảo mật JWT bí mật tối thiểu 32 ký tự",
    )
    JWT_ALGORITHM: str = "HS256"
    # Mặc định 7 ngày (10080 phút) theo kiến trúc Tuần 2; sẽ giảm xuống 15-30 phút khi triển khai Refresh Token ở tuần sau
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080
    JWT_ISSUER: str = "nutrisnap-api"
    BCRYPT_ROUNDS: int = 12

    AUTH_COOKIE_NAME: str = "access_token"
    AUTH_COOKIE_SECURE: bool = False
    AUTH_COOKIE_SAMESITE: str = "lax"

    # Thời gian sống mặc định (TTL) cho hành động chờ xác nhận (PendingAction)
    PENDING_ACTION_TTL_MINUTES: int = 10

    # Cấu hình CSDL và môi trường
    DATABASE_URL: str = "sqlite:///./nutrisnap.db"
    APP_ENV: str = "development"
    DEV_MOBILE_ORIGIN: str = ""
    # Danh sách origin được phép khi deploy, phân tách bằng dấu phẩy (vd: https://localhost,capacitor://localhost)
    CORS_ORIGINS: str = ""
    DEBUG: bool = True

    # Đăng nhập Google: OAuth Client ID (Google Cloud Console) được chấp nhận làm "aud" của ID token,
    # phân tách bằng dấu phẩy (Web client ID; app Android dùng chính Web client ID làm serverClientId).
    # Để trống = tắt đăng nhập Google.
    GOOGLE_CLIENT_IDS: str = ""

    # Khóa mã hóa nội dung tin nhắn (chat AI, hành động chờ, tin nhắn bạn bè) bằng AES-256-GCM khi lưu CSDL.
    # Bắt buộc ở production (>= 32 ký tự, vd: openssl rand -hex 32). Để trống ở dev/test thì suy ra từ JWT_SECRET_KEY.
    # KHÔNG đổi khóa khi đã có dữ liệu: tin nhắn cũ sẽ không giải mã được.
    CHAT_ENCRYPTION_KEY: str = ""

    # Cấu hình AI Orchestrator & LLM Client
    GEMINI_MODEL: str = "gemini-1.5-flash"
    LLM_TIMEOUT_SECONDS: int = 8
    LLM_MAX_TOOL_ROUNDS: int = 3
    USE_LLM: bool = True

    # Cấu hình Rate Limiting (slowapi / limits)
    RATE_LIMIT_STORAGE_URI: str = "memory://"
    RATE_LIMIT_FAIL_OPEN: bool = True
    TRUSTED_PROXIES: list[str] = []

    # Ngưỡng giới hạn tần suất API (W6 Rate Limiting)
    AUTH_RATE_LIMIT: str = "10/minute"
    AUTH_LOGOUT_RATE_LIMIT: str = "30/minute"
    ASSISTANT_CHAT_RATE_LIMIT: str = "15/minute"
    FOODS_SEARCH_RATE_LIMIT: str = "30/minute"
    DATA_MUTATION_RATE_LIMIT: str = "20/minute"
    DEFAULT_GET_RATE_LIMIT: str = "120/minute"
    REPORT_MONTHLY_RATE_LIMIT: str = "20/minute"
    HABIT_STATUS_RATE_LIMIT: str = "30/minute"
    SECURITY_GUARDRAIL_RATE_LIMIT: str = "5/minute"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("DEV_MOBILE_ORIGIN")
    @classmethod
    def validate_mobile_origin(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value:
            return ""
        origin = urlsplit(value)
        if (origin.scheme != "http" or not origin.hostname or "*" in value
                or origin.username or origin.password or origin.port
                or origin.path or origin.query or origin.fragment):
            raise ValueError("DEV_MOBILE_ORIGIN must be an exact http://host origin without port or path")
        return value

    @property
    def mobile_dev_origins(self) -> list[str]:
        if self.APP_ENV != "development":
            return []
        origins = ["https://localhost", "http://localhost", "capacitor://localhost"]
        if self.DEV_MOBILE_ORIGIN:
            origins.append(self.DEV_MOBILE_ORIGIN)
        return origins

    @property
    def google_client_ids(self) -> list[str]:
        return [c.strip() for c in self.GOOGLE_CLIENT_IDS.split(",") if c.strip()]

    @property
    def extra_cors_origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str) -> str:
        """Kiểm định tính hợp lệ của JWT_SECRET_KEY theo chuẩn bảo mật."""
        if not v or len(v.strip()) < 32:
            raise ValueError(
                "LỖI BẢO MẬT: Biến môi trường 'JWT_SECRET_KEY' chưa được thiết lập hoặc ngắn hơn 32 ký tự. "
                "Vui lòng tạo khóa an toàn (ví dụ: openssl rand -hex 32) và thiết lập trong .env"
            )
        return v.strip()

    @property
    def SECRET_KEY(self) -> str:
        return self.JWT_SECRET_KEY



# Hàm factory lấy settings mới
def get_settings(**kwargs) -> Settings:
    return Settings(**kwargs)


# Khởi tạo instance toàn cục
settings: Settings = Settings()
