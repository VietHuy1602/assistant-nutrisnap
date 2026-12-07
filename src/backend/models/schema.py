import uuid
from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import Column, LargeBinary, UniqueConstraint
from sqlmodel import Field, SQLModel

from src.backend.core.crypto import EncryptedText

# Múi giờ chuẩn Việt Nam (UTC+7)
VN_TIMEZONE = timezone(timedelta(hours=7))


def utc_now() -> datetime:
    """Trả về thời gian UTC có thông tin múi giờ (timezone-aware) chuẩn hóa."""
    return datetime.now(UTC)


def get_vn_today() -> date:
    """Trả về ngày hiện tại theo giờ Việt Nam (UTC+7) để tránh lệch ngày vào sáng sớm."""
    return datetime.now(VN_TIMEZONE).date()


def to_vn(dt: datetime) -> datetime:
    """Đổi một mốc thời gian sang giờ Việt Nam. Giá trị không có múi giờ (đọc từ CSDL) được hiểu là UTC."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(VN_TIMEZONE)


def vn_date_of(dt: datetime | date | str) -> date:
    """Ngày theo giờ Việt Nam của một mốc thời gian (bữa ăn ghi lúc 0h–7h sáng vẫn thuộc đúng ngày đó)."""
    if isinstance(dt, datetime):
        return to_vn(dt).date()
    if isinstance(dt, date):
        return dt
    return vn_date_of(datetime.fromisoformat(str(dt)))


def get_vn_now() -> datetime:
    """Trả về thời gian hiện tại theo múi giờ Việt Nam (UTC+7)."""
    return datetime.now(VN_TIMEZONE)


# 1. Bảng Người dùng (Gốc)
class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(default="", index=True, nullable=False)
    email: str = Field(unique=True, index=True, nullable=False)
    password_hash: str = Field(nullable=False)
    full_name: str | None = Field(default=None, max_length=100, nullable=True)
    is_active: bool = Field(default=True, nullable=False)
    is_admin: bool = Field(default=False, nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)

    @property
    def hashed_password(self) -> str:
        """Alias tương thích ngược cho password_hash."""
        return self.password_hash

    @hashed_password.setter
    def hashed_password(self, value: str) -> None:
        self.password_hash = value



# Tài khoản đăng nhập bên ngoài liên kết với người dùng (hiện có: Google). subject = mã người dùng phía Google ("sub").
class AuthIdentity(SQLModel, table=True):
    __tablename__ = "auth_identities"
    __table_args__ = (UniqueConstraint("provider", "subject", name="uq_auth_identity_provider_subject"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    provider: str = Field(nullable=False, max_length=20)  # google
    subject: str = Field(nullable=False, max_length=255)
    email: str | None = Field(default=None, max_length=255)
    created_user: bool = Field(default=False, nullable=False)  # tài khoản được tạo bằng chính đăng nhập này (chưa có mật khẩu)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)
    last_login_at: datetime | None = Field(default=None)


# Nhật ký đăng nhập (thành công / thất bại) để người dùng và quản trị viên theo dõi
class LoginEvent(SQLModel, table=True):
    __tablename__ = "login_events"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int | None = Field(default=None, foreign_key="users.id", ondelete="CASCADE", index=True)
    method: str = Field(nullable=False, max_length=20)  # password | google
    success: bool = Field(nullable=False)
    reason: str | None = Field(default=None, max_length=60)  # lý do thất bại (không lưu mật khẩu)
    ip: str | None = Field(default=None, max_length=64)
    user_agent: str | None = Field(default=None, max_length=200)
    created_at: datetime = Field(default_factory=utc_now, nullable=False, index=True)


# 2. Bảng Mục tiêu cá nhân (Khóa ngoại -> users.id, ON DELETE CASCADE)
# Bổ sung đầy đủ các trường lưu trữ hồ sơ thể trạng và chỉ số Goal Planner
class Goal(SQLModel, table=True):
    __tablename__ = "goals"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    gender: str = Field(default="male", nullable=False)  # male / female / other
    age: int = Field(default=25, nullable=False)
    height_cm: float = Field(default=170.0, nullable=False)
    current_weight_kg: float = Field(default=65.0, nullable=False)
    target_weight: float = Field(nullable=False)
    activity_level: str = Field(default="moderate", nullable=False)  # sedentary, light, moderate, active, very_active
    goal_type: str = Field(default="maintain", nullable=False)  # lose_weight, maintain, gain_muscle
    weekly_pace_kg: float = Field(default=0.0, nullable=False)
    bmr_calories: float = Field(default=1600.0, nullable=False)
    tdee_calories: float = Field(nullable=False)
    target_calories: float = Field(default=2000.0, nullable=False)
    target_protein_g: float = Field(default=120.0, nullable=False)
    target_carbs_g: float = Field(default=200.0, nullable=False)
    target_fat_g: float = Field(default=50.0, nullable=False)
    daily_budget_vnd: int = Field(default=60000, nullable=False)
    updated_at: datetime = Field(default_factory=utc_now, nullable=False)


# 3. Bảng Tham chiếu Dinh dưỡng Thực phẩm (Độc lập, food_name UNIQUE để hỗ trợ Upsert)
class FoodReference(SQLModel, table=True):
    __tablename__ = "food_references"

    id: int | None = Field(default=None, primary_key=True)
    food_name: str = Field(index=True, unique=True, nullable=False)
    calories_per_100g: float = Field(nullable=False)
    protein_per_100g: float = Field(nullable=False)
    carbs_per_100g: float = Field(nullable=False)
    fat_per_100g: float = Field(nullable=False)
    avg_price_vnd: int = Field(default=0, nullable=False)
    default_serving_g: float = Field(default=100.0, nullable=False)
    serving_label: str = Field(default="100g", nullable=False)


# 3b. Bảng dinh dưỡng chuẩn quốc tế USDA FoodData Central (FNDDS + SR Legacy), tên tiếng Anh.
# Chỉ dùng để tra dinh dưỡng cho món AI nhận diện được nhưng chưa có trong food_references;
# không tham gia gợi ý món theo giá (không có giá VNĐ).
class UsdaFood(SQLModel, table=True):
    __tablename__ = "usda_foods"

    fdc_id: int = Field(primary_key=True)
    description: str = Field(index=True, nullable=False)
    source: str = Field(nullable=False, description="fndds (món đã chế biến) hoặc sr_legacy (thực phẩm cơ bản)")
    category: str = Field(default="", nullable=False)
    calories_per_100g: float = Field(nullable=False)
    protein_per_100g: float = Field(default=0.0, nullable=False)
    carbs_per_100g: float = Field(default=0.0, nullable=False)
    fat_per_100g: float = Field(default=0.0, nullable=False)


# 4. Bảng Nhật ký Cân nặng (Khóa ngoại -> users.id, ON DELETE CASCADE)
# Sử dụng ngày theo giờ Việt Nam (UTC+7)
class WeightLog(SQLModel, table=True):
    __tablename__ = "weight_logs"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    weight_kg: float = Field(nullable=False)
    logged_date: date = Field(default_factory=get_vn_today, nullable=False)


# 5. Bảng Bữa ăn (Khóa ngoại -> users.id, ON DELETE CASCADE)
class Meal(SQLModel, table=True):
    __tablename__ = "meals"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    meal_type: str = Field(nullable=False)  # breakfast / lunch / dinner / snack
    image_path: str | None = Field(default=None)
    logged_at: datetime = Field(default_factory=utc_now, nullable=False)


# 6. Bảng Chi tiết Món ăn (Khóa ngoại -> meals.id ON DELETE CASCADE & food_references.id ON DELETE RESTRICT)
class MealItem(SQLModel, table=True):
    __tablename__ = "meal_items"

    id: int | None = Field(default=None, primary_key=True)
    meal_id: int = Field(
        foreign_key="meals.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    food_id: int = Field(
        foreign_key="food_references.id",
        ondelete="RESTRICT",
        index=True,
        nullable=False,
    )
    estimated_gram: float = Field(nullable=False)
    estimated_calories: float = Field(nullable=False)


# 7. Bảng Phiên Hội thoại Trợ lý Ảo (Khóa ngoại -> users.id, ON DELETE CASCADE)
class ChatSession(SQLModel, table=True):
    __tablename__ = "chat_sessions"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    started_at: datetime = Field(default_factory=utc_now, nullable=False)


# 8. Bảng Tin nhắn Chi tiết (Khóa ngoại -> chat_sessions.id, ON DELETE CASCADE)
class ChatMessage(SQLModel, table=True):
    __tablename__ = "chat_messages"

    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(
        foreign_key="chat_sessions.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    sender_role: str = Field(nullable=False)  # user / assistant
    # Mã hóa AES-256-GCM khi lưu (src/backend/core/crypto.py)
    content: str = Field(sa_column=Column(EncryptedText, nullable=False))
    tool_name: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# 9. Bảng Hành động Chờ xác nhận (Two-Step Confirmation Flow - README_04)
class PendingAction(SQLModel, table=True):
    __tablename__ = "pending_actions"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        index=True,
    )
    user_id: int = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    tool_name: str = Field(default="log_meal", nullable=False)
    payload: str = Field(sa_column=Column(EncryptedText, nullable=False))  # JSON tham số đã validate, mã hóa khi lưu
    status: str = Field(default="pending", index=True, nullable=False)  # pending | confirmed | cancelled | expired
    created_at: datetime = Field(default_factory=utc_now, nullable=False)
    expires_at: datetime = Field(nullable=False)
    resolved_at: datetime | None = Field(default=None, nullable=True)



# 10. Thực đơn gợi ý (Generate Meal Plan) – lưu bản người dùng đã đồng ý
class MealPlan(SQLModel, table=True):
    __tablename__ = "meal_plans"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    start_date: str = Field(nullable=False)  # YYYY-MM-DD
    days: int = Field(default=1, nullable=False)
    plan_json: str = Field(nullable=False)
    status: str = Field(default="accepted", nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# 11. Món người dùng không thích – thực đơn sau sẽ không đề xuất lại
class FoodDislike(SQLModel, table=True):
    __tablename__ = "food_dislikes"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    food_id: int = Field(foreign_key="food_references.id", ondelete="CASCADE", index=True, nullable=False)
    reason: str | None = Field(default=None, max_length=40)  # lý do người dùng chọn khi đổi món
    note: str | None = Field(default=None, max_length=200)
    avoid_group: str | None = Field(default=None, max_length=20)  # nguồn đạm cần tránh (dị ứng / không thích nguyên liệu)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# 12. Công thức nấu (nguyên liệu + cách nấu) – tạo một lần bằng AI rồi lưu lại dùng chung
class FoodRecipe(SQLModel, table=True):
    __tablename__ = "food_recipes"

    id: int | None = Field(default=None, primary_key=True)
    food_id: int = Field(foreign_key="food_references.id", ondelete="CASCADE", unique=True, index=True, nullable=False)
    recipe_json: str = Field(nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class UserPreference(SQLModel, table=True):
    """Câu trả lời khảo sát khi tạo tài khoản + hồ sơ ăn uống do AI tổng hợp."""

    __tablename__ = "user_preferences"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", unique=True, index=True, nullable=False)
    age_group: str | None = Field(default=None, max_length=1)
    activity: str | None = Field(default=None, max_length=1)
    goal: str | None = Field(default=None, max_length=1)
    pace: str | None = Field(default=None, max_length=1)
    diet: str | None = Field(default=None, max_length=1)
    taste: str | None = Field(default=None, max_length=1)
    protein: str | None = Field(default=None, max_length=1)
    allergies: str | None = Field(default=None, max_length=300)
    cooking: str | None = Field(default=None, max_length=1)
    meals: str | None = Field(default=None, max_length=1)
    daily_budget_vnd: int | None = Field(default=None)
    summary: str | None = Field(default=None)
    summary_source: str | None = Field(default=None, max_length=10)
    avoid_keywords: str | None = Field(default="[]")
    avoid_groups: str | None = Field(default="[]")
    analysis_json: str | None = Field(default=None)  # Phân tích nhu cầu (khảo sát + mục tiêu) do AI tạo
    updated_at: datetime = Field(default_factory=utc_now, nullable=False)


# Bảng Checklist món ăn theo thực đơn đã đồng ý: mỗi món trong thực đơn được tick khi người dùng chụp ảnh món đó.
# Ảnh lưu trực tiếp trong CSDL (đã nén ở client) để chạy được cả trên SQLite lẫn Postgres/Neon.
class MealChecklistEntry(SQLModel, table=True):
    __tablename__ = "meal_checklist_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "entry_date", "meal_type", "food_id", name="uq_checklist_user_date_meal_food"),
    )

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(
        foreign_key="users.id",
        ondelete="CASCADE",
        index=True,
        nullable=False,
    )
    entry_date: date = Field(default_factory=get_vn_today, index=True, nullable=False)
    meal_type: str = Field(nullable=False)  # breakfast / lunch / snack / dinner
    food_id: int = Field(nullable=False)
    food_name: str = Field(nullable=False, max_length=200)
    note: str | None = Field(default=None, max_length=500)
    # Số gam người dùng nhập khi chụp (không đoán); calo tính từ food_references và lưu thành bữa ăn ở bảng meals
    grams: float | None = Field(default=None)
    meal_id: int | None = Field(default=None, foreign_key="meals.id", ondelete="SET NULL")
    photo: bytes = Field(sa_column=Column(LargeBinary, nullable=False))
    photo_content_type: str = Field(default="image/jpeg", nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# Bạn đồng hành: mã mời riêng của mỗi người dùng (đổi được bất cứ lúc nào)
class BuddyCode(SQLModel, table=True):
    __tablename__ = "buddy_codes"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", unique=True, index=True, nullable=False)
    code: str = Field(unique=True, index=True, nullable=False, max_length=12)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# Bạn đồng hành: liên kết 2 chiều (user_low_id < user_high_id để không trùng cặp)
class BuddyLink(SQLModel, table=True):
    __tablename__ = "buddy_links"
    __table_args__ = (UniqueConstraint("user_low_id", "user_high_id", name="uq_buddy_pair"),)

    id: int | None = Field(default=None, primary_key=True)
    user_low_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    user_high_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# Mục tiêu nhỏ mỗi tuần do Coach đề xuất và người dùng chọn (một mục tiêu / tuần)
class WeeklyGoal(SQLModel, table=True):
    __tablename__ = "weekly_goals"
    __table_args__ = (UniqueConstraint("user_id", "week_start", name="uq_weekly_goal_user_week"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    week_start: date = Field(nullable=False, index=True)  # thứ Hai của tuần áp dụng
    goal_key: str = Field(nullable=False, max_length=40)
    target: int = Field(nullable=False)
    param: int | None = Field(default=None)  # tham số riêng của mục tiêu (ví dụ số bước mỗi ngày)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# Bạn đồng hành: lời cổ vũ có sẵn (tối đa 1 lần / người / ngày)
class BuddyCheer(SQLModel, table=True):
    __tablename__ = "buddy_cheers"

    id: int | None = Field(default=None, primary_key=True)
    from_user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    to_user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    kind: str = Field(nullable=False, max_length=30)
    cheer_date: date = Field(default_factory=get_vn_today, nullable=False, index=True)
    read: bool = Field(default=False, nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# Tin nhắn giữa hai bạn đồng hành. Gắn với kết nối: hủy kết nối thì xóa luôn cuộc trò chuyện.
class BuddyMessage(SQLModel, table=True):
    __tablename__ = "buddy_messages"

    id: int | None = Field(default=None, primary_key=True)
    link_id: int = Field(foreign_key="buddy_links.id", ondelete="CASCADE", index=True, nullable=False)
    from_user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    body: str = Field(sa_column=Column(EncryptedText, nullable=False))  # mã hóa khi lưu; giới hạn 500 ký tự ở API
    read: bool = Field(default=False, nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False, index=True)


# Thử thách nhóm 7 ngày giữa những người là bạn đồng hành
class GroupChallenge(SQLModel, table=True):
    __tablename__ = "group_challenges"

    id: int | None = Field(default=None, primary_key=True)
    creator_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    kind: str = Field(nullable=False, max_length=30)  # active_days | team_dishes
    target: int = Field(nullable=False)
    start_date: date = Field(nullable=False)
    end_date: date = Field(nullable=False, index=True)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class GroupChallengeMember(SQLModel, table=True):
    __tablename__ = "group_challenge_members"
    __table_args__ = (UniqueConstraint("challenge_id", "user_id", name="uq_group_member"),)

    id: int | None = Field(default=None, primary_key=True)
    challenge_id: int = Field(foreign_key="group_challenges.id", ondelete="CASCADE", index=True, nullable=False)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    left: bool = Field(default=False, nullable=False)
    joined_at: datetime = Field(default_factory=utc_now, nullable=False)


# Số bước chân mỗi ngày đồng bộ từ Health Connect (chỉ đọc, do người dùng cho phép)
class DailySteps(SQLModel, table=True):
    __tablename__ = "daily_steps"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_daily_steps_user_day"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    day: date = Field(nullable=False, index=True)
    steps: int = Field(nullable=False)
    # Calo vận động do điện thoại/đồng hồ đo, đọc từ Health Connect (ActiveCaloriesBurned) – không quy đổi từ bước chân
    active_kcal: float | None = Field(default=None)
    source: str = Field(default="health_connect", nullable=False, max_length=30)
    updated_at: datetime = Field(default_factory=utc_now, nullable=False)


# ---------------------------------------------------------------------------
# Phần thưởng: điểm "Lá", vật phẩm, giữ chuỗi, quà minh họa
# ---------------------------------------------------------------------------

# Sổ điểm Lá: mỗi lần cộng/trừ là một dòng; `ref` duy nhất theo người dùng để không cộng trùng
class LeafTransaction(SQLModel, table=True):
    __tablename__ = "leaf_transactions"
    __table_args__ = (UniqueConstraint("user_id", "ref", name="uq_leaf_user_ref"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    amount: int = Field(nullable=False)
    kind: str = Field(nullable=False, max_length=20)  # quest | bonus | badge | group | gift_in | gift_out | shop | prize
    ref: str = Field(nullable=False, max_length=80)
    note: str = Field(default="", max_length=120)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# Vật phẩm sở hữu (chậu cây, trang trí vườn, khung ảnh, giao diện, giữ chuỗi...)
class OwnedItem(SQLModel, table=True):
    __tablename__ = "owned_items"
    __table_args__ = (UniqueConstraint("user_id", "item_key", name="uq_owned_item"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    item_key: str = Field(nullable=False, max_length=40)
    quantity: int = Field(default=1, nullable=False)  # dùng cho vật phẩm tiêu hao (giữ chuỗi)
    acquired_at: datetime = Field(default_factory=utc_now, nullable=False)


# Ngày được "giữ chuỗi" (dùng 1 lượt giữ chuỗi khi lỡ ghi bữa)
class StreakFreezeDay(SQLModel, table=True):
    __tablename__ = "streak_freeze_days"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_freeze_user_day"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    day: date = Field(nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


# Lựa chọn của người dùng: vật phẩm đang dùng, có tham gia bảng xếp hạng nhóm không
class RewardProfile(SQLModel, table=True):
    __tablename__ = "reward_profiles"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", unique=True, index=True, nullable=False)
    pot: str = Field(default="pot_clay", max_length=40)
    deco: str | None = Field(default=None, max_length=40)
    frame: str | None = Field(default=None, max_length=40)
    theme: str | None = Field(default=None, max_length=40)
    leaderboard_opt_in: bool = Field(default=False, nullable=False)


# Đổi quà minh họa (thiết bị điện tử giả tưởng) bằng Lá
class PrizeRedemption(SQLModel, table=True):
    __tablename__ = "prize_redemptions"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE", index=True, nullable=False)
    prize_key: str = Field(nullable=False, max_length=40)
    cost: int = Field(nullable=False)
    code: str = Field(nullable=False, max_length=20)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)
