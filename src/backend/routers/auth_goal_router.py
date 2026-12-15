"""
src/backend/routers/auth_goal_router.py
Router tích hợp Phân hệ Xác thực (Authentication) + Mục tiêu Dinh dưỡng (Goal Planner)
+ Tra cứu Dữ liệu Món ăn (Food References) theo chuẩn Zero-Trust và An toàn Y tế.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from src.backend.core.config import settings
from src.backend.exceptions.auth import (
    EmailAlreadyExistsError,
    InactiveUserError,
    InvalidCredentialsError,
)
from src.backend.models.database import get_session
from src.backend.models.schema import FoodReference, Goal, WeightLog, get_vn_today
from src.backend.schemas.api_contract import (
    RESPONSIBLE_NUTRITION_DISCLAIMER,
    AuthResponse,
    BaseResponse,
    FoodReferenceItem,
    FoodSearchResponse,
    GoalCreateRequest,
    GoalResponse,
    UserLoginRequest,
    UserPublicResponse,
    UserRegisterRequest,
    WeightHistoryResponse,
    WeightLogRequest,
    WeightLogResponse,
)
from src.backend.services.api_security import rate_limit_dependency
from src.backend.services.auth_guard import (
    AuthenticatedUser,
    get_current_active_user,
    get_current_user,
    verify_csrf_protection,
)
from src.backend.services.auth_service import (
    authenticate_user,
    create_access_token,
    delete_auth_cookie,
    register_user as register_user_service,
    register_with_initial_goal,
    set_auth_cookie,
)
from src.backend.services.goal_service import (
    GoalPlanInput,
    GoalPlanResponse,
    log_user_weight,
    save_or_update_user_goal,
)
from src.backend.services.login_service import (
    AccountSecurityOut,
    GoogleLoginError,
    account_security,
    google_enabled,
    login_with_google,
    record_login,
    verify_google_id_token,
)

router = APIRouter(prefix="/api/v1", tags=["Auth & Goal Management"])


class UserRegisterWithGoalRequest(BaseModel):
    """Mô hình dữ liệu cho endpoint đăng ký tài khoản kèm mục tiêu cá nhân ban đầu."""

    username: str = Field(..., min_length=3, max_length=50, description="Tên đăng nhập")
    email: str = Field(..., max_length=100, description="Địa chỉ email")
    password: str = Field(..., min_length=8, description="Mật khẩu bảo mật")
    initial_goal: GoalPlanInput | None = Field(
        default=None,
        description="Mục tiêu dinh dưỡng khởi đầu (tùy chọn)",
    )


class AuthWithGoalResponse(BaseModel):
    """Phản hồi kết quả đăng ký kết hợp khởi tạo mục tiêu."""

    success: bool = True
    message: str
    has_goal: bool
    user: UserPublicResponse
    goal: GoalPlanResponse | None = None


# ==============================================================================
# PHÂN HỆ AUTHENTICATION
# ==============================================================================


@router.post(
    "/auth/register-with-goal",
    response_model=AuthWithGoalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tài khoản kèm mục tiêu dinh dưỡng ban đầu trong 1 Transaction duy nhất",
    dependencies=[
        Depends(rate_limit_dependency("auth_register_goal", settings.AUTH_RATE_LIMIT)),
        Depends(verify_csrf_protection),
    ],
)
def register_user_with_initial_goal(
    req: UserRegisterWithGoalRequest,
    response: Response,
    session: Session = Depends(get_session),
):
    """Đăng ký tài khoản người dùng và thiết lập mục tiêu ban đầu theo cơ chế giao dịch Atomic (tất cả hoặc không).

    Tự động cấp phát JWT HttpOnly Cookie để đăng nhập ngay sau khi tạo tài khoản.
    """
    new_user, goal_resp = register_with_initial_goal(
        session=session,
        username=req.username,
        email=req.email,
        password=req.password,
        initial_goal=req.initial_goal,
    )

    token, expires_in = create_access_token({
        "sub": str(new_user.id),
        "username": new_user.username,
        "email": new_user.email,
    })
    set_auth_cookie(response, token)

    return AuthWithGoalResponse(
        success=True,
        message="Đăng ký tài khoản và thiết lập mục tiêu ban đầu thành công!",
        has_goal=goal_resp is not None,
        user=UserPublicResponse.model_validate(new_user),
        goal=goal_resp,
    )


@router.post(
    "/auth/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tài khoản người dùng chuẩn",
    dependencies=[
        Depends(rate_limit_dependency("auth_register", settings.AUTH_RATE_LIMIT)),
        Depends(verify_csrf_protection),
    ],
)
def register_user(
    req: UserRegisterRequest,
    session: Session = Depends(get_session),
):
    """Đăng ký tài khoản mới. Trả về thông tin người dùng và gợi ý thiết lập mục tiêu."""
    try:
        from src.backend.schemas.auth import RegisterRequest

        clean_email = str(req.email).strip().lower()
        new_user = register_user_service(
            db=session,
            data=RegisterRequest(
                email=clean_email,
                password=req.password,
                full_name=req.full_name,
            ),
        )
        if req.username and req.username.strip():
            new_user.username = req.username.strip()
            session.add(new_user)
            session.commit()
            session.refresh(new_user)
    except EmailAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email đã tồn tại trong hệ thống",
        ) from exc

    return AuthResponse(
        success=True,
        message="Đăng ký tài khoản thành công! Vui lòng thiết lập mục tiêu dinh dưỡng.",
        has_goal=False,
        user=UserPublicResponse.model_validate(new_user),
    )


@router.post(
    "/auth/login",
    response_model=AuthResponse,
    summary="Đăng nhập và cấp phát HttpOnly Cookie JWT",
    dependencies=[
        Depends(rate_limit_dependency("auth_login", settings.AUTH_RATE_LIMIT)),
        Depends(verify_csrf_protection),
    ],
)
def login_user(
    req: UserLoginRequest,
    response: Response,
    request: Request,
    session: Session = Depends(get_session),
):
    """Đăng nhập hệ thống, kiểm tra mật khẩu bcrypt và cấp phát HttpOnly Cookie SameSite=Lax.

    Response trả về AuthResponse chứa user và expires_in, TUYỆT ĐỐI KHÔNG chứa access_token trong body.
    """
    ident = req.username_or_email or (str(req.email) if req.email else "")
    try:
        user = authenticate_user(session, ident, req.password)
    except InactiveUserError as exc:
        record_login(session, request, "password", False, reason="tai_khoan_bi_khoa", user_id=_user_id_for(session, ident))
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị vô hiệu hóa",
        ) from exc
    except (InvalidCredentialsError, Exception) as exc:
        record_login(session, request, "password", False, reason="sai_thong_tin", user_id=_user_id_for(session, ident))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    record_login(session, request, "password", True, user_id=user.id)
    token, expires_in = create_access_token(
        subject=str(user.id),
        extra_claims={"username": user.username, "email": user.email},
    )
    set_auth_cookie(response, token)

    existing_goal = session.exec(select(Goal).where(Goal.user_id == user.id)).first()
    return AuthResponse(
        success=True,
        message="Đăng nhập thành công qua HttpOnly Cookie.",
        has_goal=existing_goal is not None,
        user=UserPublicResponse.model_validate(user),
        token_type="bearer",
        expires_in=expires_in,
    )


def _user_id_for(session: Session, ident: str) -> int | None:
    """Gắn lần đăng nhập thất bại vào đúng tài khoản (nếu có) để chủ tài khoản thấy trong lịch sử."""
    ident = (ident or "").strip()
    if not ident:
        return None
    from src.backend.models.schema import User

    u = session.exec(select(User).where((User.email == ident.lower()) | (User.username == ident))).first()
    return u.id if u else None


class GoogleLoginRequest(BaseModel):
    id_token: str = Field(..., min_length=20, max_length=4096, description="ID token Google nhận được ở ứng dụng")


@router.get("/auth/google/config", summary="Đăng nhập Google có được bật trên máy chủ không")
def google_config():
    return {"enabled": google_enabled()}


@router.post(
    "/auth/google",
    response_model=AuthResponse,
    summary="Đăng nhập / đăng ký bằng Google (ID token) và cấp HttpOnly Cookie JWT",
    dependencies=[
        Depends(rate_limit_dependency("auth_google", settings.AUTH_RATE_LIMIT)),
        Depends(verify_csrf_protection),
    ],
)
def login_google(req: GoogleLoginRequest, response: Response, request: Request, session: Session = Depends(get_session)):
    try:
        claims = verify_google_id_token(req.id_token)
        user, created = login_with_google(session, claims)
    except GoogleLoginError as exc:
        record_login(session, request, "google", False, reason="token_khong_hop_le")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    record_login(session, request, "google", True, user_id=user.id, reason="tao_tai_khoan" if created else None)
    token, expires_in = create_access_token(subject=str(user.id), extra_claims={"username": user.username, "email": user.email})
    set_auth_cookie(response, token)
    existing_goal = session.exec(select(Goal).where(Goal.user_id == user.id)).first()
    return AuthResponse(
        success=True,
        message="Đăng nhập Google thành công." if not created else "Đã tạo tài khoản bằng Google.",
        has_goal=existing_goal is not None,
        user=UserPublicResponse.model_validate(user),
        token_type="bearer",
        expires_in=expires_in,
    )


@router.get("/auth/security", response_model=AccountSecurityOut, summary="Tài khoản đăng nhập liên kết và lịch sử đăng nhập gần đây")
def account_security_endpoint(current_user: AuthenticatedUser = Depends(get_current_active_user), session: Session = Depends(get_session)):
    return account_security(session, current_user)


@router.get(
    "/auth/me",
    response_model=AuthResponse,
    summary="Lấy thông tin tài khoản hiện tại từ HttpOnly Cookie",
)
def get_current_user_profile(
    current_user: AuthenticatedUser = Depends(get_current_active_user),
    session: Session = Depends(get_session),
):
    """Xác thực người dùng từ Cookie JWT và trả về thông tin hồ sơ."""
    existing_goal = session.exec(select(Goal).where(Goal.user_id == current_user.id)).first()
    has_goal = existing_goal is not None

    return AuthResponse(
        success=True,
        message="Phiên đăng nhập hợp lệ.",
        has_goal=has_goal,
        user=UserPublicResponse.model_validate(current_user),
    )


@router.post(
    "/auth/logout",
    response_model=BaseResponse,
    summary="Đăng xuất và xóa HttpOnly Cookie",
    dependencies=[
        Depends(verify_csrf_protection),
        Depends(rate_limit_dependency("auth_logout", settings.AUTH_LOGOUT_RATE_LIMIT)),
    ],
)
def logout_user(response: Response):
    """Đăng xuất, xóa HttpOnly Cookie khỏi trình duyệt."""
    delete_auth_cookie(response)
    return BaseResponse(
        success=True,
        message="Đã đăng xuất an toàn.",
        disclaimer=RESPONSIBLE_NUTRITION_DISCLAIMER,
    )


# ==============================================================================
# PHÂN HỆ GOAL PLANNER
# ==============================================================================


@router.get(
    "/goals",
    response_model=GoalResponse,
    summary="Lấy mục tiêu dinh dưỡng hiện tại của tài khoản",
)
def get_user_goal(
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Truy vấn mục tiêu cá nhân đã lưu trong CSDL của đúng tài khoản (Zero-Trust)."""
    goal = session.exec(select(Goal).where(Goal.user_id == current_user.id)).first()
    if goal:
        return GoalResponse(
            id=goal.id or 1,
            user_id=goal.user_id,
            target_weight=goal.target_weight,
            bmr_calories=goal.bmr_calories,
            tdee_calories=goal.tdee_calories,
            target_calories=goal.target_calories,
            target_protein_g=goal.target_protein_g,
            target_carbs_g=goal.target_carbs_g,
            target_fat_g=goal.target_fat_g,
            daily_budget_vnd=goal.daily_budget_vnd,
            disclaimer=RESPONSIBLE_NUTRITION_DISCLAIMER,
        )

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Người dùng chưa thiết lập mục tiêu dinh dưỡng.",
    )


@router.post(
    "/goals",
    response_model=GoalResponse,
    summary="Thiết lập hoặc cập nhật mục tiêu dinh dưỡng cá nhân",
    dependencies=[
        Depends(rate_limit_dependency("goals_mutation", settings.DATA_MUTATION_RATE_LIMIT)),
        Depends(verify_csrf_protection),
    ],
)
def create_or_update_goal_endpoint(
    req: GoalCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Thiết lập hoặc cập nhật mục tiêu dinh dưỡng cá nhân.

    Tính toán BMR (Mifflin-St Jeor), TDEE, rào chắn an toàn y tế và lưu CSDL.
    """
    plan_input = GoalPlanInput(
        gender=req.gender,
        age=req.age,
        height_cm=req.height_cm,
        current_weight_kg=req.current_weight_kg,
        target_weight_kg=req.target_weight_kg,
        activity_level=req.activity_level,
        goal_type=req.goal_type,
        weekly_pace_kg=req.weekly_pace_kg,
        daily_budget_vnd=req.daily_budget_vnd,
    )

    plan_res = save_or_update_user_goal(
        session=session,
        authenticated_user_id=current_user.id,
        plan_input=plan_input,
    )

    # Xử lý trường hợp lâm sàng đặc biệt: TDEE <= 1200 kcal khi giảm cân
    warning_note = ""
    target_calories = plan_res.target_calories
    if req.goal_type == "lose_weight" and plan_res.tdee_calories <= 1200.0:
        target_calories = plan_res.tdee_calories
        warning_note = (
            " Cảnh báo y tế: TDEE của bạn thấp (<=1200 kcal). Để giảm cân an toàn, "
            "bạn nên tăng cường vận động thể chất thay vì cắt giảm sâu calo."
        )

    return GoalResponse(
        id=plan_res.id or 1,
        user_id=current_user.id,
        target_weight=plan_res.target_weight,
        bmr_calories=plan_res.bmr_calories,
        tdee_calories=plan_res.tdee_calories,
        target_calories=target_calories,
        target_protein_g=plan_res.target_protein_g,
        target_carbs_g=plan_res.target_carbs_g,
        target_fat_g=plan_res.target_fat_g,
        daily_budget_vnd=plan_res.daily_budget_vnd,
        disclaimer=RESPONSIBLE_NUTRITION_DISCLAIMER + warning_note,
    )


# ==============================================================================
# PHÂN HỆ THEO DÕI CÂN NẶNG
# ==============================================================================


@router.post(
    "/weight",
    response_model=WeightLogResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ghi nhận chỉ số cân nặng hàng ngày",
    dependencies=[
        Depends(rate_limit_dependency("weight_mutation", settings.DATA_MUTATION_RATE_LIMIT)),
        Depends(verify_csrf_protection),
    ],
)
def log_weight_endpoint(
    req: WeightLogRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Ghi nhận chỉ số cân nặng hàng ngày vào CSDL."""
    target_date = datetime.strptime(req.logged_date, "%Y-%m-%d").date() if req.logged_date else get_vn_today()
    try:
        weight_entry = log_user_weight(
            session=session,
            authenticated_user_id=current_user.id,
            weight_kg=req.weight_kg,
            logged_date=target_date,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return WeightLogResponse(
        id=weight_entry.id or 1,
        user_id=current_user.id,
        weight_kg=weight_entry.weight_kg,
        logged_date=weight_entry.logged_date.strftime("%Y-%m-%d"),
        notes=req.notes,
        created_at=datetime.now(UTC),
    )


@router.get(
    "/weight/history",
    response_model=WeightHistoryResponse,
    summary="Lấy lịch sử theo dõi cân nặng của người dùng",
)
def get_weight_history_endpoint(
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Lấy danh sách nhật ký cân nặng từ bảng weight_logs theo authenticated_user_id."""
    statement = (
        select(WeightLog)
        .where(WeightLog.user_id == current_user.id)
        .order_by(WeightLog.logged_date.desc())  # type: ignore
    )
    logs = session.exec(statement).all()

    goal = session.exec(select(Goal).where(Goal.user_id == current_user.id)).first()
    target_w = goal.target_weight if goal else 65.0

    if logs:
        items = [
            WeightLogResponse(
                id=log.id or 1,
                user_id=log.user_id,
                weight_kg=log.weight_kg,
                logged_date=log.logged_date.strftime("%Y-%m-%d"),
                notes=None,
                created_at=datetime.now(UTC),
            )
            for log in logs
        ]
        curr_w = logs[0].weight_kg
    else:
        # Fallback dữ liệu mẫu nếu chưa có lịch sử
        curr_w = 68.5
        items = [
            WeightLogResponse(
                id=1,
                user_id=current_user.id,
                weight_kg=curr_w,
                logged_date=datetime.now(UTC).strftime("%Y-%m-%d"),
                notes="Đo vào buổi sáng",
                created_at=datetime.now(UTC),
            )
        ]

    return WeightHistoryResponse(
        items=items,
        current_weight=curr_w,
        target_weight=target_w,
    )


# ==============================================================================
# PHÂN HỆ THAM CHIẾU THỰC PHẨM (CSDL 500 MÓN VIỆT)
# ==============================================================================


@router.get(
    "/foods/search",
    response_model=FoodSearchResponse,
    summary="Tìm kiếm món ăn trong CSDL tham chiếu",
    dependencies=[Depends(rate_limit_dependency("foods_search", settings.FOODS_SEARCH_RATE_LIMIT))],
)
def search_foods(
    q: str = Query(..., min_length=1, description="Từ khóa tên món ăn"),
    session: Session = Depends(get_session),
):
    """Tìm kiếm nhanh món ăn trong CSDL bảng food_references."""
    clean_q = q.strip().lower()
    statement = select(FoodReference).where(FoodReference.food_name.ilike(f"%{clean_q}%")).limit(20)  # type: ignore
    results = session.exec(statement).all()

    if results:
        items = [
            FoodReferenceItem(
                id=item.id or 1,
                food_name=item.food_name,
                calories_per_100g=item.calories_per_100g,
                protein_per_100g=item.protein_per_100g,
                carbs_per_100g=item.carbs_per_100g,
                fat_per_100g=item.fat_per_100g,
                avg_price_vnd=item.avg_price_vnd,
            )
            for item in results
        ]
        return FoodSearchResponse(total=len(items), items=items)

    # Dữ liệu fallback chuẩn nếu CSDL rỗng hoặc từ khóa chung
    mock_items = [
        FoodReferenceItem(
            id=1,
            food_name="Phở bò tái",
            calories_per_100g=115.0,
            protein_per_100g=8.5,
            carbs_per_100g=14.2,
            fat_per_100g=2.8,
            avg_price_vnd=40000,
        ),
        FoodReferenceItem(
            id=2,
            food_name="Cơm tấm sườn nướng",
            calories_per_100g=245.0,
            protein_per_100g=14.5,
            carbs_per_100g=25.0,
            fat_per_100g=9.8,
            avg_price_vnd=35000,
        ),
    ]
    matched = [m for m in mock_items if clean_q in m.food_name.lower()]
    items_to_return = matched if matched else mock_items
    return FoodSearchResponse(total=len(items_to_return), items=items_to_return)
