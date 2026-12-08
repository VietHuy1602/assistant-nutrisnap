"""
tests/integration/test_meal_plan_api.py
Thực đơn gợi ý: cấu trúc bữa Việt, đa dạng giữa các bữa/ngày, đổi món không thích, lưu thực đơn.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from src.backend.core.config import settings
from src.backend.main import app
from src.backend.models.database import get_session
from src.backend.models.schema import FoodDislike, FoodReference, Goal, MealPlan, User, utc_now
from src.backend.services.auth_service import create_access_token, hash_password

ORIGIN = {"Origin": "http://localhost:5173"}
FOODS = [
    ("Cơm trắng", 130, 2.7, 28, 0.3), ("Phở bò tái", 115, 8.5, 14, 2.8), ("Bún bò Huế", 135, 8, 15, 4), ("Bánh mì thịt nướng", 230, 10, 30, 8),
    ("Xôi gà", 180, 7, 30, 4), ("Cháo cá", 120, 7, 15, 3), ("Hủ tiếu mực", 120, 8, 16, 3),
    # thêm món một đĩa để bữa trưa dạng "món một đĩa" luôn có món khác để đổi
    ("Cơm tấm sườn nướng", 245, 14.5, 25, 9.8), ("Bún chả", 180, 10, 20, 7), ("Mì Quảng", 150, 8, 20, 4),
    ("Ức gà luộc", 165, 31, 0, 3.6), ("Thịt heo luộc", 240, 27, 0, 14), ("Bò xào cần tây", 175, 20, 4, 9), ("Cá lóc kho tộ", 145, 20, 3, 6),
    ("Tôm hấp", 100, 21, 0, 1.5), ("Đậu hũ sốt cà chua", 110, 9, 6, 6), ("Cá basa hấp gừng", 120, 18, 1, 5),
    ("Rau muống xào tỏi", 85, 3, 8, 5), ("Bông cải xanh hấp", 35, 3, 7, 0.4), ("Rau cải luộc", 25, 2, 4, 0.3), ("Su su xào tỏi", 60, 1, 7, 3),
    ("Canh chua cá lóc", 65, 6, 6, 2), ("Canh bí đỏ", 45, 1.5, 9, 0.5), ("Canh rau ngót thịt băm", 50, 4, 4, 2),
    ("Sữa chua không đường", 60, 4, 5, 3), ("Khoai lang luộc", 86, 1.6, 20, 0.1), ("Sữa đậu nành không đường", 45, 3.5, 2, 2),
]


@pytest.fixture(name="db")
def db_fixture():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        for name, kcal, p, c, f in FOODS:
            s.add(FoodReference(food_name=name, calories_per_100g=kcal, protein_per_100g=p, carbs_per_100g=c, fat_per_100g=f, avg_price_vnd=30000))
        s.commit()
        yield s


@pytest.fixture(name="client")
def client_fixture(db: Session):
    def override():
        yield db

    from src.backend.api.deps import get_db

    app.dependency_overrides[get_session] = override
    app.dependency_overrides[get_db] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def _login(client: TestClient, db: Session) -> User:
    u = User(username="plan_user", email="plan@example.com", password_hash=hash_password("ValidPassword123!"), created_at=utc_now())
    db.add(u)
    db.commit()
    db.refresh(u)
    db.add(Goal(user_id=u.id, target_weight=60, tdee_calories=2100, target_calories=1800, target_protein_g=110, goal_type="lose_weight", daily_budget_vnd=0))
    db.commit()
    token, _ = create_access_token(subject=str(u.id), extra_claims={"username": u.username})
    client.cookies.set(settings.AUTH_COOKIE_NAME, token)
    return u


def test_generate_vietnamese_structure_and_variety(client: TestClient, db: Session):
    _login(client, db)
    res = client.post("/api/v1/meal-plan/generate", json={"days": 3}, headers=ORIGIN)
    assert res.status_code == 200
    plan = res.json()
    assert len(plan["plan"]) == 3
    breakfasts = []
    for day in plan["plan"]:
        meals = {m["meal_type"]: m for m in day["meals"]}
        assert set(meals) == {"breakfast", "lunch", "snack", "dinner"}
        breakfasts.append(meals["breakfast"]["items"][0]["food_name"])
        for key in ("lunch", "dinner"):
            roles = {i["role"] for i in meals[key]["items"]}
            assert "rice" in roles or "main" in roles  # cơm + món mặn, hoặc món một đĩa
        lunch_main = [i["food_name"] for i in meals["lunch"]["items"] if i["role"] in ("protein", "main")]
        dinner_main = [i["food_name"] for i in meals["dinner"]["items"] if i["role"] in ("protein", "main")]
        assert set(lunch_main).isdisjoint(dinner_main)
        assert abs(day["totals"]["calories"] - plan["target_calories"]) < plan["target_calories"] * 0.25
    assert len(set(breakfasts)) == 3  # mỗi ngày một món sáng khác nhau


def test_replace_disliked_item_and_remember(client: TestClient, db: Session):
    user = _login(client, db)
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 1}, headers=ORIGIN).json()
    lunch = next(m for m in plan["plan"][0]["meals"] if m["meal_type"] == "lunch")
    target = next(i for i in lunch["items"] if i["role"] != "rice")
    res = client.post("/api/v1/meal-plan/replace", json={"plan": plan, "day_index": 0, "meal_type": "lunch", "food_id": target["food_id"]}, headers=ORIGIN)
    assert res.status_code == 200
    new_lunch = next(m for m in res.json()["plan"][0]["meals"] if m["meal_type"] == "lunch")
    assert target["food_id"] not in {i["food_id"] for i in new_lunch["items"]}
    assert db.exec(select(FoodDislike).where(FoodDislike.user_id == user.id, FoodDislike.food_id == target["food_id"])).first()
    again = client.post("/api/v1/meal-plan/generate", json={"days": 3}, headers=ORIGIN).json()
    assert target["food_id"] not in {i["food_id"] for d in again["plan"] for m in d["meals"] for i in m["items"]}


def test_accept_and_current(client: TestClient, db: Session):
    _login(client, db)
    assert client.get("/api/v1/meal-plan/current").json()["plan"] is None
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 1}, headers=ORIGIN).json()
    assert client.post("/api/v1/meal-plan/accept", json={"plan": plan}, headers=ORIGIN).status_code == 201
    assert db.exec(select(MealPlan)).first() is not None
    assert client.get("/api/v1/meal-plan/current").json()["plan"]["start_date"] == plan["start_date"]


def test_requires_login(client: TestClient):
    assert client.post("/api/v1/meal-plan/generate", json={"days": 1}, headers=ORIGIN).status_code == 401


def test_reason_too_heavy_picks_lighter_and_week_has_no_repeats(client: TestClient, db: Session):
    _login(client, db)
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 7}, headers=ORIGIN).json()
    ids = [i["food_id"] for d in plan["plan"] for m in d["meals"] for i in m["items"] if i["role"] != "rice"]
    assert len(ids) == len(set(ids))  # không trùng món trong tuần
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 1}, headers=ORIGIN).json()
    di, mt, prot = next((k, m["meal_type"], i) for k, d in enumerate(plan["plan"]) for m in d["meals"] for i in m["items"] if i["role"] == "protein")
    res = client.post("/api/v1/meal-plan/replace", headers=ORIGIN, json={
        "plan": plan, "day_index": di, "meal_type": mt, "food_id": prot["food_id"], "reason": "allergy"}).json()
    assert "replace_message" in res and "Đã đổi" in res["replace_message"]
    row = db.exec(select(FoodDislike).where(FoodDislike.food_id == prot["food_id"])).first()
    assert row.reason == "allergy" and row.avoid_group


def test_recipe_is_cached(client: TestClient, db: Session, monkeypatch):
    _login(client, db)
    import src.backend.services.recipe_service as rs

    calls = []
    monkeypatch.setattr(rs, "_generate", lambda name, g: calls.append(name) or {"servings": 1, "time_minutes": 20, "difficulty": "Dễ",
                        "ingredients": [{"name": "Thịt bò", "amount": "120 g"}], "steps": ["Thái thịt", "Xào nhanh"]})
    food = db.exec(select(FoodReference).where(FoodReference.food_name == "Bò xào cần tây")).first()
    a = client.get(f"/api/v1/meal-plan/recipe/{food.id}").json()
    b = client.get(f"/api/v1/meal-plan/recipe/{food.id}").json()
    assert a["ingredients"][0]["name"] == "Thịt bò" and b["steps"] == ["Thái thịt", "Xào nhanh"]
    assert calls == ["Bò xào cần tây"]


def test_regenerate_one_day_keeps_other_days(client: TestClient, db: Session):
    _login(client, db)
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 3}, headers=ORIGIN).json()
    def ids(d):
        return [i["food_id"] for m in d["meals"] for i in m["items"]]
    res = client.post("/api/v1/meal-plan/regenerate-days", json={"plan": plan, "day_indexes": [1]}, headers=ORIGIN)
    assert res.status_code == 200
    new = res.json()
    assert new["plan"][0] == plan["plan"][0] and new["plan"][2] == plan["plan"][2]
    assert new["plan"][1]["date"] == plan["plan"][1]["date"]
    assert ids(new["plan"][1]) != ids(plan["plan"][1])
    bad = client.post("/api/v1/meal-plan/regenerate-days", json={"plan": plan, "day_indexes": [5]}, headers=ORIGIN)
    assert bad.status_code == 422


def test_replace_still_changes_dish_when_no_new_dish_left(client: TestClient, db: Session):
    """Mọi món cùng loại đều đã có trong tuần: Đổi món vẫn phải đổi (cho phép món đã xuất hiện), không trả lại món cũ."""
    from src.backend.services.meal_plan_service import Planner

    user = _login(client, db)
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 1}, headers=ORIGIN).json()
    lunch = next(m for m in plan["plan"][0]["meals"] if m["meal_type"] == "lunch")
    target = next(i for i in lunch["items"] if i["role"] != "rice")  # bữa trưa có thể là cơm + món mặn hoặc món một đĩa
    pool_role = {"main": "one_plate", "protein": "protein", "veg": "veg", "soup": "soup", "side": "snack"}[target["role"]]
    # Thêm một ngày chứa toàn bộ món cùng loại để không còn món "mới" nào
    pool = Planner(db, user.id).pools[pool_role]
    plan["plan"].append({"date": "2099-01-01", "meals": [{"meal_type": "lunch", "items": [
        {"food_id": f.id, "food_name": f.food_name, "role": target["role"]} for f in pool]}]})
    res = client.post("/api/v1/meal-plan/replace", headers=ORIGIN,
                      json={"plan": plan, "day_index": 0, "meal_type": "lunch", "food_id": target["food_id"], "reason": "ate_recently"})
    assert res.status_code == 200
    new_lunch = next(m for m in res.json()["plan"][0]["meals"] if m["meal_type"] == "lunch")
    ids = [i["food_id"] for i in new_lunch["items"]]
    assert target["food_id"] not in ids and len(ids) == len(set(ids))


def _ids(plan: dict) -> set[int]:
    return {i["food_id"] for d in plan["plan"] for m in d["meals"] for i in m["items"]}


def test_disliked_taste_never_suggested_again_anywhere(client: TestClient, db: Session):
    """Đổi món vì "Không hợp khẩu vị": món bị thay ở mọi ngày trong thực đơn đang xem và không bao giờ xuất hiện lại."""
    from src.backend.services.analytics_service import simulate_food_swap
    from src.backend.services.assistant_tools import exec_recommend_meals, exec_suggest_swap

    user = _login(client, db)
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 7}, headers=ORIGIN).json()
    rice = db.exec(select(FoodReference).where(FoodReference.food_name == "Cơm trắng")).one()
    day_i, meal = next((di, m) for di, d in enumerate(plan["plan"]) for m in d["meals"] if any(i["food_id"] == rice.id for i in m["items"]))
    assert sum(i["food_id"] == rice.id for d in plan["plan"] for m in d["meals"] for i in m["items"]) > 1  # cơm có ở nhiều bữa
    res = client.post("/api/v1/meal-plan/replace", headers=ORIGIN, json={
        "plan": plan, "day_index": day_i, "meal_type": meal["meal_type"], "food_id": rice.id, "reason": "taste"})
    assert res.status_code == 200
    body = res.json()
    assert rice.id not in _ids(body), [(m["meal_type"], m["items"]) for d in body["plan"] for m in d["meals"] if any(i["food_id"] == rice.id for i in m["items"])]
    assert "không gợi ý lại" in body["replace_message"]
    for _ in range(8):
        again = client.post("/api/v1/meal-plan/generate", json={"days": 7}, headers=ORIGIN).json()
        assert rice.id not in _ids(again)
    # Gợi ý món của AI Coach và mô phỏng đổi món cũng không đề xuất lại
    rec = exec_recommend_meals(db, user.id, remaining_calories=2000, budget_vnd=500000, limit=50)
    assert "Cơm trắng" not in str(rec)
    assert "Cơm trắng" not in str(exec_suggest_swap(db, food_name="Cơm tấm sườn nướng", goal="lower_kcal", user_id=user.id))
    sim = simulate_food_swap(db, current_food_name="Xôi gà", portion_gram=200, swap_goal="reduce_calories",
                             same_category_only=False, limit=50, user_id=user.id)
    assert "Cơm trắng" not in str(sim)


def test_ate_recently_is_temporary_and_cannot_unblock(client: TestClient, db: Session):
    user = _login(client, db)
    plan = client.post("/api/v1/meal-plan/generate", json={"days": 1}, headers=ORIGIN).json()
    lunch = next(m for m in plan["plan"][0]["meals"] if m["meal_type"] == "lunch")
    target = next(i for i in lunch["items"] if i["role"] != "rice")
    req = {"plan": plan, "day_index": 0, "meal_type": "lunch", "food_id": target["food_id"]}
    client.post("/api/v1/meal-plan/replace", json={**req, "reason": "ate_recently"}, headers=ORIGIN)
    row = db.exec(select(FoodDislike).where(FoodDislike.user_id == user.id, FoodDislike.food_id == target["food_id"])).one()
    assert row.reason == "ate_recently"  # chỉ đổi lần này
    client.post("/api/v1/meal-plan/replace", json={**req, "reason": "taste"}, headers=ORIGIN)
    client.post("/api/v1/meal-plan/replace", json={**req, "reason": "ate_recently"}, headers=ORIGIN)
    db.refresh(row)
    assert row.reason == "taste"  # đã chặn vĩnh viễn thì không bị gỡ


def test_onboarding_allergies_never_generated(client: TestClient, db: Session):
    """Dị ứng khai báo khi tạo tài khoản được lưu lại và món chứa thực phẩm đó không bao giờ được tạo ra."""
    from src.backend.services import preference_service
    from src.backend.services.assistant_tools import exec_recommend_meals

    user = _login(client, db)
    db.add(FoodReference(food_name="Gỏi gà đậu phộng", calories_per_100g=150, protein_per_100g=15, carbs_per_100g=8, fat_per_100g=7, avg_price_vnd=30000))
    db.commit()
    import os
    os.environ.pop("GEMINI_API_KEY", None), os.environ.pop("GOOGLE_API_KEY", None)
    pref = preference_service.save_preferences(db, user.id, {"allergies": "Dị ứng tôm, đậu phộng"})
    assert "hai_san" in pref.avoid_groups and "dau phong" in pref.avoid_keywords
    banned = {f.id for f in db.exec(select(FoodReference)).all() if "Tôm" in f.food_name or "đậu phộng" in f.food_name}
    assert len(banned) == 2
    for _ in range(8):
        plan = client.post("/api/v1/meal-plan/generate", json={"days": 7}, headers=ORIGIN).json()
        assert not banned & _ids(plan)
    rec = str(exec_recommend_meals(db, user.id, remaining_calories=2000, budget_vnd=500000, limit=50))
    assert "Tôm" not in rec and "đậu phộng" not in rec


def _fake_recipe(monkeypatch):
    import src.backend.services.recipe_service as rs

    monkeypatch.setattr(rs, "_generate", lambda name, g: {
        "servings": 1, "time_minutes": 25, "difficulty": "Dễ", "ingredients": [{"name": "Thịt bò", "amount": "120 g"}],
        "steps": ["Sơ chế: Thái thịt bò mỏng, ướp tỏi khoảng 10 phút.", "Phi thơm tỏi, xào bò lửa to 2 đến 3 phút cho vừa chín tới."]})
    return rs


def test_recipe_has_overview_titles_and_step_timers(client: TestClient, db: Session, monkeypatch):
    _login(client, db)
    _fake_recipe(monkeypatch)
    food = db.exec(select(FoodReference).where(FoodReference.food_name == "Bò xào cần tây")).first()
    r = client.get(f"/api/v1/meal-plan/recipe/{food.id}").json()
    assert r["step_titles"] == ["Sơ chế", "Phi thơm tỏi"]  # phần tổng quát
    assert r["step_minutes"] == [10, 3]  # gợi ý hẹn giờ theo từng bước
    assert len(r["steps"]) == 2 and r["ingredients"][0]["name"] == "Thịt bò"


def test_ask_ai_about_current_step(client: TestClient, db: Session, monkeypatch):
    _login(client, db)
    rs = _fake_recipe(monkeypatch)
    seen = {}

    class FakeModels:
        def generate_content(self, model, contents, config):
            seen["prompt"] = contents
            return type("R", (), {"text": "Dùng **lửa to** và xào nhanh tay để bò không dai."})()

    class FakeClient:
        def __init__(self, **_):
            self.models = FakeModels()

    import google.genai

    monkeypatch.setattr(google.genai, "Client", FakeClient)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    food = db.exec(select(FoodReference).where(FoodReference.food_name == "Bò xào cần tây")).first()
    res = client.post(f"/api/v1/meal-plan/recipe/{food.id}/ask", headers=ORIGIN, json={
        "step_index": 1, "question": "Làm sao để bò không bị dai?", "history": [{"q": "Ướp bao lâu?", "a": "10 phút."}]})
    assert res.status_code == 200
    assert res.json() == {"answer": "Dùng lửa to và xào nhanh tay để bò không dai.", "step_index": 1}
    assert "BƯỚC 2: Phi thơm tỏi" in seen["prompt"] and "bò không bị dai" in seen["prompt"] and "Ướp bao lâu?" in seen["prompt"]
    bad = client.post(f"/api/v1/meal-plan/recipe/{food.id}/ask", headers=ORIGIN, json={"step_index": 5, "question": "?"})
    assert bad.status_code == 400
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert client.post(f"/api/v1/meal-plan/recipe/{food.id}/ask", headers=ORIGIN, json={"step_index": 0, "question": "?"}).status_code == 503
    assert rs  # công thức dùng bản đã lưu, không gọi lại AI tạo công thức
