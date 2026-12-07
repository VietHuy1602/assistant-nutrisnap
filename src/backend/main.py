"""
src/backend/main.py
Điểm khởi chạy ứng dụng Backend FastAPI cho dự án NutriSnap.
Cung cấp tài liệu tương tác Swagger UI tại /docs theo chuẩn REST API Contract.
Cấu hình CORS hỗ trợ HttpOnly Cookie an toàn (allow_credentials=True).
Zero-Trust Authentication: Xác thực người dùng qua HttpOnly Cookie 'access_token'.
Tích hợp router auth_goal_router quản lý toàn bộ luồng Auth + Goal + Dữ liệu món ăn.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from sqlmodel import Session
from starlette.middleware.base import BaseHTTPMiddleware

from src.ai.config import is_live_ai_available
from src.backend.core.config import settings
from src.backend.core.crypto import ensure_encryption_key
from src.backend.models.database import get_session, init_db
from src.backend.routers.admin_router import router as admin_router
from src.backend.routers.analytics_router import router as analytics_router
from src.backend.routers.assistant_router import router as assistant_router
from src.backend.routers.auth_goal_router import router as auth_goal_router
from src.backend.routers.buddy_router import router as buddy_router
from src.backend.routers.challenge_router import router as challenge_router
from src.backend.routers.chat import router as chat_router
from src.backend.routers.coach_router import router as coach_router
from src.backend.routers.diary_router import router as diary_router
from src.backend.routers.health_router import router as health_router
from src.backend.routers.journey_router import router as journey_router
from src.backend.routers.meal_plan_router import router as meal_plan_router
from src.backend.routers.meal_router import router as meal_router
from src.backend.routers.preference_router import router as preference_router
from src.backend.routers.report_router import router as report_router
from src.backend.routers.rewards_router import router as rewards_router
from src.backend.routers.roadmap_router import router as roadmap_router
from src.backend.schemas.api_contract import (
    RESPONSIBLE_NUTRITION_DISCLAIMER,
    HealthCheckResponse,
    MealPreviewItem,
    MealPreviewRequest,
    MealPreviewResponse,
    WeightHistoryResponse,
    WeightLogRequest,
    WeightLogResponse,
)
from src.backend.services.api_security import (
    SecurityHeadersMiddleware,
    _global_rate_limiter,
    limiter,
    rate_limit_dependency,
)
from src.backend.services.auth_guard import (
    AuthenticatedUser,
    get_current_user,
    verify_csrf_protection,
)
from src.backend.services.nutrition_service import get_daily_dashboard_data

logger = logging.getLogger("nutrisnap.api")

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Khởi tạo CSDL khi ứng dụng FastAPI khởi động."""
    ensure_encryption_key()  # fail-fast nếu thiếu/sai khóa mã hóa tin nhắn ở production
    init_db()
    yield


# Khởi tạo ứng dụng FastAPI với siêu dữ liệu OpenAPI đầy đủ
app = FastAPI(
    title="🥗 NutriSnap - Virtual AI Nutrition Assistant API",
    description="""
API Backend cho hệ thống Trợ lý ảo Dinh dưỡng NutriSnap (Đồ án CSC10014 - FIT HCMUS).
- Phân định ranh giới LLM & Backend an toàn.
- Tính toán Calo tất định từ CSDL tham chiếu 500 món Việt.
- Cơ chế xác thực an toàn qua HttpOnly JWT Cookie và Two-Step Confirmation.
- Module Smart Goal Planner (BMR Mifflin-St Jeor, TDEE, Phân bổ Macro y khoa).
    """,
    version="1.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Gắn slowapi limiter vào app.state
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> Response:
    return Response(
        content='{"detail": "Quá nhiều yêu cầu (Rate limit exceeded). Vui lòng thử lại sau ít phút."}',
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        media_type="application/json",
        headers={"Retry-After": "60"},
    )


class DefaultGetRateLimitMiddleware(BaseHTTPMiddleware):
    """Áp dụng default GET rate limit (120 req/phút) cho các GET endpoint chưa có annotation riêng."""

    EXEMPT_PATHS = {
        "/health",
        "/api/v1/health",
        "/api/v1/ping",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/favicon.ico",
    }
    EXPLICIT_PATHS = {
        "/api/v1/foods/search",
        "/api/v1/reports/monthly",
        "/api/v1/reports/habit-status",
        "/api/v1/reports/security-guardrail",
    }

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path.rstrip("/")
        if request.method == "GET":
            if path in self.EXEMPT_PATHS:
                return await call_next(request)
            if path not in self.EXPLICIT_PATHS:
                try:
                    _global_rate_limiter.check_rate_limit(
                        request=request,
                        scope="get_default",
                        max_requests=settings.DEFAULT_GET_RATE_LIMIT,
                    )
                except HTTPException as exc:
                    return Response(
                        status_code=exc.status_code,
                        content=f'{{"detail": "{exc.detail}"}}',
                        media_type="application/json",
                        headers=dict(exc.headers or {}),
                    )
        return await call_next(request)


# Cấu hình CORS chặt chẽ: Bắt buộc allow_credentials=True để trình duyệt gửi HttpOnly Cookie
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        *settings.mobile_dev_origins,
        *settings.extra_cors_origins,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Gắn Default GET Rate Limit Middleware và Security Headers Middleware
app.add_middleware(DefaultGetRateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

# Nối toàn bộ router Auth + Goal + Weight + Food references + Assistant + Analytics + Reports
app.include_router(auth_goal_router)
app.include_router(meal_router)
app.include_router(assistant_router)
app.include_router(chat_router)
app.include_router(analytics_router)
app.include_router(report_router)
app.include_router(admin_router)
app.include_router(meal_plan_router)
app.include_router(preference_router)
app.include_router(diary_router)
app.include_router(challenge_router)
app.include_router(buddy_router)
app.include_router(coach_router)
app.include_router(journey_router)
app.include_router(health_router)
app.include_router(rewards_router)
app.include_router(roadmap_router)



# ==============================================================================
# HEALTH CHECK
# ==============================================================================


@app.get("/api/v1/health", response_model=HealthCheckResponse, tags=["Health"])
@app.get("/health", response_model=HealthCheckResponse, tags=["Health"])
@app.get("/api/v1/ping", response_model=HealthCheckResponse, tags=["Health"])
def health_check():
    """Kiểm tra tình trạng hoạt động của hệ thống Backend và kết nối AI."""
    ai_live = is_live_ai_available()
    return HealthCheckResponse(
        success=True,
        status="ok",
        ai_provider="gemini",
        ai_live=ai_live,
        message="NutriSnap API is running healthy." if ai_live else "NutriSnap API is running in offline fallback mode.",
        disclaimer=RESPONSIBLE_NUTRITION_DISCLAIMER,
    )


# ==============================================================================
# PHÂN HỆ GHI NHẬN BỮA ĂN (MEAL LOGGING - TWO-STEP CONFIRMATION)
# ==============================================================================


@app.post(
    "/api/v1/meals/preview",
    response_model=MealPreviewResponse,
    tags=["Meal Logging"],
    dependencies=[
        Depends(verify_csrf_protection),
        Depends(rate_limit_dependency("meal_preview", settings.DATA_MUTATION_RATE_LIMIT)),
    ],
)
def preview_meal(req: MealPreviewRequest):
    """Bước 1 (Two-Step Confirmation): Phân tích ảnh/giọng nói để tạo bản nháp.

    Frontend hiển thị danh sách món ăn để người dùng chỉnh sửa số gam trước khi lưu.
    """
    # 400g Phở bò tái: 4 * 115 = 460 kcal, 4 * 8.5 = 34g protein, 4 * 14.2 = 56.8g carbs, 4 * 2.8 = 11.2g fat
    return MealPreviewResponse(
        status="pending_confirmation",
        meal_type=req.meal_type,
        detected_items=[
            MealPreviewItem(
                food_id=1,
                food_name="Phở bò tái",
                estimated_gram=400.0,
                estimated_calories=460.0,
                protein_g=34.0,
                carbs_g=56.8,
                fat_g=11.2,
                confidence=0.92,
            )
        ],
        total_estimated_calories=460.0,
        disclaimer=RESPONSIBLE_NUTRITION_DISCLAIMER,
    )


# ==============================================================================
# PHÂN HỆ DASHBOARD DINH DƯỠNG TRONG NGÀY (DAILY DASHBOARD - ALIAS)
# ==============================================================================


@app.get(
    "/api/v1/dashboard/daily",
    tags=["Dashboard"],
)
def get_daily_dashboard_legacy(
    date_str: str | None = Query(None, alias="date"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Cung cấp tổng hợp Calo, 3 thanh Macro và danh sách bữa ăn hôm nay (Alias)."""
    target_dt = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else None
    return get_daily_dashboard_data(session, current_user.id, target_dt)


# ==============================================================================
# PHÂN HỆ TRỢ LÝ ẢO AI (ASSISTANT CHAT & ACTION CARDS)
# ==============================================================================

@app.post(
    "/api/v1/weight",
    response_model=WeightLogResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Weight Tracking"],
    dependencies=[
        Depends(verify_csrf_protection),
        Depends(rate_limit_dependency("weight_mutation", settings.DATA_MUTATION_RATE_LIMIT)),
    ],
)
def log_weight(
    req: WeightLogRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Ghi nhận chỉ số cân nặng hàng ngày."""
    today = req.logged_date or datetime.now(UTC).strftime("%Y-%m-%d")
    return WeightLogResponse(
        id=1,
        user_id=current_user.id,
        weight_kg=req.weight_kg,
        logged_date=today,
        notes=req.notes,
        created_at=datetime.now(UTC),
    )


@app.get(
    "/api/v1/weight/history",
    response_model=WeightHistoryResponse,
    tags=["Weight Tracking"],
)
def get_weight_history(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Lấy lịch sử theo dõi cân nặng của người dùng."""
    return WeightHistoryResponse(
        items=[
            WeightLogResponse(
                id=1,
                user_id=current_user.id,
                weight_kg=68.5,
                logged_date=datetime.now(UTC).strftime("%Y-%m-%d"),
                notes="Đo vào buổi sáng",
                created_at=datetime.now(UTC),
            )
        ],
        current_weight=68.5,
        target_weight=65.0,
    )


if __name__ == "__main__":
    import uvicorn

    from src.backend.services.port_utils import ensure_port_available

    port = 8000
    host = "127.0.0.1"
    ensure_port_available(port=port, host=host, auto_kill=True)
    uvicorn.run("src.backend.main:app", host=host, port=port, reload=True)

