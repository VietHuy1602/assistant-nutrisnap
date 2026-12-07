"""
scripts/seed_test_account.py
Nạp 1 tài khoản test có đủ dữ liệu để thử toàn bộ chức năng NutriSnap:
- Mục tiêu dinh dưỡng (giảm cân) + khảo sát sở thích (bỏ qua màn onboarding).
- 45 ngày cân nặng giảm dần (biểu đồ xu hướng, báo cáo tháng).
- Thực đơn gợi ý đã "Đồng ý" cho 45 ngày qua + 2 ngày tới (mục Thực đơn = checklist).
- Bữa ăn có calo theo đúng thực đơn (Tổng quan, Thói quen, Báo cáo tháng), vài ngày bỏ trống.
- Checklist: ảnh từng món kèm ghi chú; hầu hết các ngày chụp đủ, vài ngày chụp một phần/không chụp;
  hôm nay chỉ mới chụp các món bữa sáng để còn món tự chụp thử.

Chạy lại được nhiều lần: xóa sạch dữ liệu cũ của tài khoản này rồi nạp lại.
Cách chạy (tại thư mục gốc):  python scripts/seed_test_account.py
"""

from __future__ import annotations

import io
import json
import random
import sys
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

root_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(root_dir))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from sqlmodel import Session, select  # noqa: E402

from src.backend.models.database import engine, init_db  # noqa: E402
from src.backend.models.schema import (  # noqa: E402
    BuddyCheer,
    BuddyLink,
    BuddyMessage,
    DailySteps,
    GroupChallenge,
    GroupChallengeMember,
    LeafTransaction,
    MealChecklistEntry,
    MealPlan,
    User,
    UserPreference,
    WeeklyGoal,
    WeightLog,
    get_vn_today,
    utc_now,
)
from src.backend.services.auth_service import hash_password  # noqa: E402
from src.backend.services.coach_service import goal_week_start  # noqa: E402
from src.backend.services.goal_service import GoalPlanInput, save_or_update_user_goal  # noqa: E402
from src.backend.services.meal_plan_service import generate_plan  # noqa: E402
from src.backend.services.nutrition_service import MealItemInput, MealLogRequest, log_user_meal  # noqa: E402
from src.backend.services.preference_service import _rule_extract, _rule_summary  # noqa: E402

USERNAME = "tester"
EMAIL = "tester@nutrisnap.vn"
PASSWORD = "NutriSnap123"
# Tài khoản thứ 2 đã kết nối "bạn đồng hành" với tài khoản test
BUDDY_USERNAME = "lan_test"
BUDDY_EMAIL = "lan@nutrisnap.vn"
PAST_DAYS = 45
FUTURE_DAYS = 0  # ngày mai CHƯA có thực đơn -> thử được gợi ý 20h

MEAL_LABEL_DB = {"breakfast": "Sáng", "lunch": "Trưa", "snack": "Phụ", "dinner": "Tối"}
MEAL_LABEL_VI = {"breakfast": "Bữa sáng", "lunch": "Bữa trưa", "snack": "Bữa phụ", "dinner": "Bữa tối"}
MEAL_TIME = {"breakfast": time(0, 30), "lunch": time(5, 15), "snack": time(8, 30), "dinner": time(12, 0)}  # UTC (= 7:30/12:15/15:30/19:00 VN)
NOTES = [
    "Ăn hết, vừa miệng", "Thêm chút nước chấm", "Chỉ ăn được một nửa", "Thêm nhiều rau", "Ngon, sẽ ăn lại",
    "Ăn ở quán gần công ty", "Tự nấu ở nhà", "Hơi nhiều dầu mỡ", "Ít cơm hơn bình thường", "No lâu",
]
PLATE_COLORS = ["#f59e0b", "#10b981", "#0ea5e9", "#f43f5e", "#8b5cf6", "#84cc16", "#ec4899"]
FONT_PATH = root_dir / "src" / "frontend" / "public" / "fonts" / "Inter-600.ttf"

# Ngày (số ngày trước hôm nay) không ăn theo/không chụp, và ngày chỉ chụp một phần
SKIPPED_DAYS = {9, 22, 30, 38}
PARTIAL_DAYS = {3, 8, 15, 16, 27, 33, 41}


def make_photo(dish: str, meal: str, day: str, seed: int) -> bytes:
    """Ảnh minh họa đĩa ăn (thay cho ảnh chụp thật) kèm tên món & ngày."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (640, 640), PLATE_COLORS[seed % len(PLATE_COLORS)])
    d = ImageDraw.Draw(img)
    d.ellipse((90, 70, 550, 530), fill="#f8fafc", outline="#e2e8f0", width=10)
    for _ in range(9):
        x, y, r = rnd.randint(190, 450), rnd.randint(170, 430), rnd.randint(26, 60)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice(PLATE_COLORS))
    try:
        big, small = ImageFont.truetype(str(FONT_PATH), 34), ImageFont.truetype(str(FONT_PATH), 24)
    except OSError:
        big = small = ImageFont.load_default()
    d.rectangle((0, 548, 640, 640), fill="#0f172a")
    d.text((24, 556), dish[:30], font=big, fill="white")
    d.text((24, 600), f"{MEAL_LABEL_VI.get(meal, meal)} · {day}", font=small, fill="#cbd5e1")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=75)
    return buf.getvalue()


SWEET_WORDS = ("sinh tố", "chè", "sữa", "nước", "trái", "bánh flan", "kem", "trà")


def note_for(food_id: int, food_name: str, rnd: random.Random) -> str | None:
    """Ghi chú lặp lại theo món để mục "NutriSnap hiểu bạn" có dữ liệu (chê mặn / ăn không hết / khen ngon)."""
    name = food_name.lower()
    if name.startswith("cơm trắng"):
        return None
    sweet = any(w in name for w in SWEET_WORDS)
    fixed = {0: "Hơi ngọt" if sweet else "Hơi mặn", 1: "Ngon, sẽ ăn lại", 2: "Chỉ ăn được một nửa"}
    if food_id % 9 in fixed:
        return fixed[food_id % 9]
    return rnd.choice(NOTES[:1] + NOTES[2:]) if rnd.random() < 0.5 else None


def seed_buddy(session: Session, tester_id: int, today) -> None:
    buddy = User(username=BUDDY_USERNAME, email=BUDDY_EMAIL, password_hash=hash_password(PASSWORD), full_name="Lan", created_at=utc_now())
    session.add(buddy)
    session.flush()
    bid = buddy.id
    assert bid is not None
    save_or_update_user_goal(
        session=session, authenticated_user_id=bid,
        plan_input=GoalPlanInput(gender="female", age=23, height_cm=158.0, current_weight_kg=55.0, target_weight_kg=55.0,
                                 goal_type="maintain", weekly_pace_kg=0.0, activity_level="light", daily_budget_vnd=60000),
    )
    start = today - timedelta(days=6)
    plan = generate_plan(session, bid, start, 7, seed=999)
    session.add(MealPlan(user_id=bid, start_date=start.isoformat(), days=7, plan_json=json.dumps(plan, ensure_ascii=False)))
    for i, day in enumerate(plan["plan"]):
        if i in (2,):
            continue
        d = start + timedelta(days=i)
        for meal in day["meals"]:
            if d == today and meal["meal_type"] not in ("breakfast", "lunch"):
                continue
            for item in meal["items"]:
                session.add(MealChecklistEntry(user_id=bid, entry_date=d, meal_type=meal["meal_type"], food_id=item["food_id"],
                                               food_name=item["food_name"], photo=make_photo(item["food_name"], meal["meal_type"], d.strftime("%d/%m/%Y"), i)))
    low, high = sorted((tester_id, bid))
    link = BuddyLink(user_low_id=low, user_high_id=high)
    session.add(link)
    session.flush()
    # Vài tin nhắn mẫu (2 tin cuối của Lan chưa đọc)
    now = datetime.now(UTC)
    for minutes_ago, sender, body, read in [
        (180, tester_id, "Chào Lan, mình mới tham gia NutriSnap nè!", True),
        (170, bid, "Hay quá! Mình đang làm thử thách 5/7 ngày, làm chung nha.", True),
        (35, bid, "Trưa nay mình ăn đúng thực đơn rồi đó 😄", False),
        (30, bid, "Mai đi chợ chung không?", False),
    ]:
        session.add(BuddyMessage(link_id=link.id, from_user_id=sender, body=body, read=read, created_at=now - timedelta(minutes=minutes_ago)))
    # Lan cổ vũ tester hôm nay (chưa đọc) + thử thách nhóm 7 ngày đang chạy
    session.add(BuddyCheer(from_user_id=bid, to_user_id=tester_id, kind="keep_going", cheer_date=today))
    group = GroupChallenge(creator_id=bid, kind="active_days", target=5, start_date=today - timedelta(days=2), end_date=today + timedelta(days=4))
    session.add(group)
    session.flush()
    for uid in (bid, tester_id):
        session.add(GroupChallengeMember(challenge_id=group.id, user_id=uid))
    session.commit()


def main() -> None:
    # --google-email ban@gmail.com: dùng Gmail này làm email của tài khoản tester để "Tiếp tục với Google"
    # bằng Gmail đó tự liên kết vào tài khoản tester có sẵn dữ liệu (vẫn đăng nhập được bằng mật khẩu).
    import argparse

    global EMAIL
    parser = argparse.ArgumentParser(description="Nạp tài khoản test đầy đủ dữ liệu")
    parser.add_argument("--google-email", help="Gmail dùng để thử đăng nhập Google cho tài khoản tester")
    args = parser.parse_args()
    if args.google_email:
        EMAIL = args.google_email.strip().lower()

    init_db()
    today = get_vn_today()
    rnd = random.Random(2026)
    with Session(engine) as session:
        for old in session.exec(select(User).where(User.username.in_([USERNAME, BUDDY_USERNAME]) | User.email.in_([EMAIL, BUDDY_EMAIL]))).all():
            session.delete(old)
        session.commit()

        user = User(username=USERNAME, email=EMAIL, password_hash=hash_password(PASSWORD), full_name="Người dùng Test", created_at=utc_now())
        session.add(user)
        session.flush()
        uid = user.id
        assert uid is not None

        save_or_update_user_goal(
            session=session,
            authenticated_user_id=uid,
            plan_input=GoalPlanInput(
                gender="male", age=24, height_cm=172.0, current_weight_kg=72.0, target_weight_kg=66.0,
                goal_type="lose_weight", weekly_pace_kg=0.5, activity_level="moderate", daily_budget_vnd=80000,
            ),
        )

        pref = UserPreference(
            user_id=uid, age_group="B", activity="C", goal="A", pace="B", diet="A", taste="D",
            protein="A", cooking="C", meals="B", daily_budget_vnd=80000, allergies="Không ăn được tôm",
        )
        pref.summary, pref.summary_source = _rule_summary(pref), "rule"
        keywords, groups = _rule_extract(pref.allergies or "")
        pref.avoid_keywords, pref.avoid_groups = json.dumps(keywords, ensure_ascii=False), json.dumps(groups)
        session.add(pref)
        session.commit()

        # Thực đơn đã đồng ý theo từng tuần, từ 45 ngày trước tới 2 ngày tới
        start = today - timedelta(days=PAST_DAYS - 1)
        end = today + timedelta(days=FUTURE_DAYS)
        plan_days: dict[str, dict] = {}
        block = 0
        cursor = start
        while cursor <= end:
            n = min(7, (end - cursor).days + 1)
            plan = generate_plan(session, uid, cursor, n, seed=100 + block)
            session.add(MealPlan(user_id=uid, start_date=cursor.isoformat(), days=n,
                                 plan_json=json.dumps(plan, ensure_ascii=False), created_at=utc_now()))
            for d in plan["plan"]:
                plan_days[d["date"]] = d
            cursor += timedelta(days=n)
            block += 1
        session.commit()

        meals_logged = photos = 0
        for offset in range(PAST_DAYS - 1, -1, -1):
            day = today - timedelta(days=offset)
            progress = (PAST_DAYS - 1 - offset) / (PAST_DAYS - 1)
            if offset % 2 == 0 or offset < 7:
                weight = round(74.0 - progress * 2.0 + (0.15 if offset % 3 == 0 else -0.05), 1)
                session.add(WeightLog(user_id=uid, weight_kg=weight, logged_date=day))
            if offset in SKIPPED_DAYS:
                continue

            for meal in plan_days[day.isoformat()]["meals"]:
                mt = meal["meal_type"]
                if offset == 0 and mt != "breakfast":
                    continue  # hôm nay: mới ăn bữa sáng
                items = meal["items"]
                log_user_meal(
                    session=session,
                    authenticated_user_id=uid,
                    req=MealLogRequest(
                        meal_type=MEAL_LABEL_DB[mt],
                        items=[MealItemInput(food_id=i["food_id"], food_name=i["food_name"], estimated_gram=i["grams"]) for i in items],
                        is_confirmed=True,
                        logged_at=datetime.combine(day, MEAL_TIME[mt], tzinfo=UTC),
                    ),
                )
                meals_logged += 1
                for k, item in enumerate(items):
                    if offset in PARTIAL_DAYS and (k + len(mt)) % 2 == 0:
                        continue  # ngày chụp thiếu vài món
                    session.add(MealChecklistEntry(
                        user_id=uid, entry_date=day, meal_type=mt, food_id=item["food_id"], food_name=item["food_name"],
                        note=note_for(item["food_id"], item["food_name"], rnd),
                        grams=item.get("grams"),  # số gam đã ăn (= khẩu phần thực đơn); calo của bữa đã nằm trong meals ở trên
                        photo=make_photo(item["food_name"], mt, day.strftime("%d/%m/%Y"), offset * 10 + k + len(mt)),
                        photo_content_type="image/jpeg",
                        created_at=datetime.combine(day, MEAL_TIME[mt], tzinfo=UTC) + timedelta(minutes=k * 2),
                    ))
                    photos += 1
            session.commit()

        seed_buddy(session, uid, today)

        # Mục tiêu tuần (Coach) + số bước chân 14 ngày như đã đồng bộ Health Connect
        session.add(WeeklyGoal(user_id=uid, week_start=goal_week_start(today), goal_key="veg", target=5))
        for i in range(14):
            session.add(DailySteps(user_id=uid, day=today - timedelta(days=i), steps=4200 + (i * 937) % 6000))
        session.commit()
        # Lá thử nghiệm để thử cửa hàng và đổi quà ngay (huy hiệu/nhiệm vụ sẽ được cộng thêm khi mở app)
        session.add(LeafTransaction(user_id=uid, amount=1000, kind="quest", ref="seed:welcome", note="Lá thử nghiệm (dữ liệu mẫu)"))
        session.commit()

    print("=" * 60)
    print("Đã nạp tài khoản test:")
    print(f"  Email / tên đăng nhập : {EMAIL}  (hoặc {USERNAME})")
    print(f"  Mật khẩu              : {PASSWORD}")
    print(f"  {PAST_DAYS} ngày dữ liệu · {block} thực đơn đã đồng ý (tới {end.strftime('%d/%m')})")
    print(f"  {meals_logged} bữa ăn có calo · {photos} ảnh món kèm ghi chú")
    print("  Hôm nay: đã chụp các món bữa sáng, còn trưa/phụ/tối để tự chụp thử")
    print(f"  Bạn đồng hành đã kết nối: {BUDDY_EMAIL} (mật khẩu như trên), có lời cổ vũ và thử thách nhóm")
    print("  Ngày mai chưa có thực đơn (thử gợi ý 20h); có mục tiêu tuần, số bước chân mẫu và 1.000 Lá thử nghiệm")
    print("=" * 60)


if __name__ == "__main__":
    main()
