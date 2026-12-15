"""Latency benchmark for the CURRENT NutriSnap build (final presentation).

In-process FastAPI TestClient, in-memory SQLite seeded with data/vn_foods.csv,
real bcrypt auth, MOCK LLM (no GEMINI_API_KEY). Measures server-side request
time only (no network, no Gemini round-trip). Writes latency_final_results.csv.
Run: python deliverables/final/bench_latency_final.py
"""
import csv, os, statistics as st, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SECRET_KEY", "x" * 64)
for k in ["AUTH_RATE_LIMIT", "ASSISTANT_CHAT_RATE_LIMIT", "DATA_MUTATION_RATE_LIMIT",
          "DEFAULT_GET_RATE_LIMIT", "FOODS_SEARCH_RATE_LIMIT", "AUTH_LOGOUT_RATE_LIMIT"]:
    os.environ[k] = "100000/minute"
os.environ.pop("GEMINI_API_KEY", None); os.environ.pop("GOOGLE_API_KEY", None)

from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine
from src.backend.main import app
from src.backend.models.database import get_session
from src.backend.api.deps import get_db
from src.backend.models.schema import FoodReference

N = 30
engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
SQLModel.metadata.create_all(engine)
db = Session(engine)
with open(ROOT / "data" / "vn_foods.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        db.add(FoodReference(food_name=r["food_name"], calories_per_100g=float(r["calories_per_100g"]),
               protein_per_100g=float(r["protein_per_100g"]), carbs_per_100g=float(r["carbs_per_100g"]),
               fat_per_100g=float(r["fat_per_100g"]), avg_price_vnd=float(r["avg_price_vnd"] or 0)))
db.commit()

def override():
    yield db
app.dependency_overrides[get_session] = override
app.dependency_overrides[get_db] = override
c = TestClient(app)
H = {"Origin": "http://localhost:5173"}

r = c.post("/api/v1/auth/register", json={"email": "bench@example.com", "password": "ValidPassw0rd!", "full_name": "Bench"}, headers=H)
assert r.status_code in (200, 201), r.text

results = {}
def timed(stage, fn, ok=(200, 201)):
    fn()  # warm-up, excluded
    xs = []
    for _ in range(N):
        t = time.perf_counter(); resp = fn(); xs.append((time.perf_counter() - t) * 1000)
        assert resp.status_code in ok, (stage, resp.status_code, resp.text[:300])
    results[stage] = xs

timed("login (bcrypt + cookie)", lambda: c.post("/api/v1/auth/login", json={"email": "bench@example.com", "password": "ValidPassw0rd!"}, headers=H))
item = {"food_id": 2, "food_name": "x", "estimated_gram": 350}
timed("meal preview (no DB write)", lambda: c.post("/api/v1/meals/log", json={"meal_type": "lunch", "items": [item], "is_confirmed": False}, headers=H))
timed("meal confirm (atomic write)", lambda: c.post("/api/v1/meals/log", json={"meal_type": "lunch", "items": [item], "is_confirmed": True}, headers=H))
timed("daily dashboard", lambda: c.get("/api/v1/meals/daily-dashboard", headers=H))
timed("food search", lambda: c.get("/api/v1/foods/search", params={"q": "phở"}, headers=H))
# Chat via API excluded: in this harness it showed erratic multi-second stalls (see missing_data.md); chat latency comes from the live eval instead.

out = Path(__file__).with_name("latency_final_results.csv")
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["stage", "n", "mean_ms", "p50_ms", "p95_ms", "max_ms", "environment"])
    for k, xs in results.items():
        s = sorted(xs)
        row = [k, len(s), round(st.mean(s), 1), round(st.median(s), 1), round(s[int(0.95 * len(s)) - 1], 1), round(s[-1], 1),
               "in-process TestClient, in-memory SQLite (500 foods), mock LLM, local Windows PC"]
        w.writerow(row); print(row[:6])
