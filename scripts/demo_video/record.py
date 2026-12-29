"""Quay video demo NutriSnap tự động bằng Playwright.

Chạy: python scripts/demo_video/record.py <username> <out_dir> [--debug]
Mật khẩu demo đọc từ biến môi trường DEMO_PASSWORD (mật khẩu thử nghiệm, không phải mật khẩu thật).
Kết quả: <out_dir>/raw.webm + <out_dir>/marks.json (mốc thời gian từng cảnh, đoạn cần cắt).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = "http://localhost:5173"
API = "http://localhost:8000/api/v1"
ROOT = Path(__file__).resolve().parents[2]
IMG_DIR = ROOT / "data" / "benchmark" / "images"

USER = sys.argv[1]
OUT = Path(sys.argv[2])
DEBUG = "--debug" in sys.argv
PASSWORD = os.environ["DEMO_PASSWORD"]
EMAIL = f"{USER}@nutrisnap.app"

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "dbg").mkdir(exist_ok=True)
marks: list[tuple[str, float]] = []
T0 = 0.0
_dbg_n = 0

CURSOR_JS = r"""
(() => {
  const install = () => {
    if (document.getElementById('__demo_cursor')) return;
    const st = document.createElement('style');
    st.textContent = `#__demo_cursor{position:fixed;left:0;top:0;width:28px;height:28px;z-index:2147483647;pointer-events:none;transition:transform .05s linear;}
      .__demo_ripple{position:fixed;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:4px solid rgba(255,140,0,.9);background:rgba(255,170,0,.25);z-index:2147483646;pointer-events:none;animation:__rp .6s ease-out forwards}
      @keyframes __rp{from{transform:scale(.3);opacity:1}to{transform:scale(1.6);opacity:0}}
      .__demo_hl{outline:4px solid #ff8c00 !important;outline-offset:4px !important;border-radius:12px;transition:outline .2s}
      .fixed.bottom-2.right-2.font-mono{display:none !important}`;
    document.documentElement.appendChild(st);
    const c = document.createElement('div');
    c.id = '__demo_cursor';
    c.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24"><path d="M3 2l7 19 2.6-7.4L20 11z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.documentElement.appendChild(c);
    const p = JSON.parse(sessionStorage.getItem('__cur') || '[768,432]');
    c.style.transform = `translate(${p[0]}px,${p[1]}px)`;
  };
  document.addEventListener('mousemove', e => {
    install();
    const c = document.getElementById('__demo_cursor');
    c.style.transform = `translate(${e.clientX}px,${e.clientY}px)`;
    sessionStorage.setItem('__cur', JSON.stringify([e.clientX, e.clientY]));
  }, true);
  document.addEventListener('mousedown', e => {
    const r = document.createElement('div'); r.className='__demo_ripple';
    r.style.left = e.clientX+'px'; r.style.top = e.clientY+'px';
    document.documentElement.appendChild(r); setTimeout(()=>r.remove(), 700);
  }, true);
  if (document.readyState !== 'loading') install(); else document.addEventListener('DOMContentLoaded', install);
})();
"""


FROM = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--from=")), None)
ORDER = ["auth", "onboarding", "goal", "seed", "meal", "capture", "manual", "dashboard", "chat", "progress", "habits", "monthly", "extras:"]
_started = FROM is None


def want(key: str) -> bool:
    global _started
    if not _started and FROM and key.startswith(FROM):
        _started = True
    return _started


def fail(page, key: str, exc: Exception) -> None:
    print(f"!!! FAIL in {key}: {exc}"[:600], flush=True)
    mark(f"fail:{key}")
    if not DEBUG:
        raise exc
    try:
        page.screenshot(path=str(OUT / "dbg" / f"FAIL_{key}.png"))
    except Exception:
        pass


def now() -> float:
    return time.time() - T0


def mark(name: str) -> None:
    marks.append((name, round(now(), 3)))
    print(f"[{now():7.2f}] {name}", flush=True)


def dbg(page: Page, name: str) -> None:
    global _dbg_n
    if DEBUG:
        _dbg_n += 1
        page.screenshot(path=str(OUT / "dbg" / f"{_dbg_n:02d}_{name}.png"))


def cut_start() -> None:
    mark("cut_start")


def cut_end() -> None:
    mark("cut_end")


def hide_dev_badge(page: Page) -> None:
    page.evaluate("""() => { for (const el of document.querySelectorAll('div,span')) {
        if (el.children.length===0 && /AI trực tuyến|API/.test(el.textContent||'') && getComputedStyle(el.closest('*')).position) {
          let n = el; while (n && getComputedStyle(n).position !== 'fixed') n = n.parentElement;
          if (n && n !== document.body) n.style.display='none'; } } }""")


def move_to(page: Page, loc, steps: int = 18) -> tuple[float, float]:
    loc.scroll_into_view_if_needed(timeout=10000)
    box = loc.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y, steps=steps)
    return x, y


def click(page: Page, loc, pause: float = 0.35, highlight: bool = False) -> None:
    loc = loc.first if hasattr(loc, "first") else loc
    loc.wait_for(state="visible", timeout=30000)
    move_to(page, loc)
    if highlight:
        loc.evaluate("e => e.classList.add('__demo_hl')")
        page.wait_for_timeout(500)
    page.wait_for_timeout(int(pause * 1000))
    loc.click()
    if highlight:
        try:
            loc.evaluate("e => e.classList.remove('__demo_hl')")
        except Exception:
            pass


def type_into(page: Page, loc, text: str, delay: int = 45, clear: bool = True) -> None:
    loc = loc.first
    click(page, loc, pause=0.15)
    if clear:
        loc.fill("")
    page.keyboard.type(text, delay=delay)


def highlight(page: Page, loc, ms: int = 1400) -> None:
    loc = loc.first
    try:
        loc.scroll_into_view_if_needed(timeout=5000)
        move_to(page, loc, steps=12)
        loc.evaluate("e => e.classList.add('__demo_hl')")
        page.wait_for_timeout(ms)
        loc.evaluate("e => e.classList.remove('__demo_hl')")
    except Exception as exc:  # noqa: BLE001
        print("highlight fail", exc)


def smooth_scroll(page: Page, dy: int, steps: int = 12, wait: int = 40) -> None:
    for _ in range(steps):
        page.mouse.wheel(0, dy / steps)
        page.wait_for_timeout(wait)


def wait_idle(page: Page, extra: int = 300) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=20000)
    except Exception:
        pass
    page.wait_for_timeout(extra)


def wait_chat(page: Page) -> None:
    """Chờ AI trả lời xong: ô nhập mở lại và không còn nút hủy yêu cầu."""
    page.wait_for_timeout(1500)
    page.wait_for_function(
        "() => { const t=document.querySelector('textarea[placeholder^=\"Nhập câu hỏi\"]');"
        " return t && !t.disabled && !document.querySelector('[aria-label=\"Hủy yêu cầu đang gửi\"]'); }",
        timeout=90000,
    )


def goto(page: Page, path: str) -> None:
    page.goto(BASE + path)
    wait_idle(page, 600)


def api_post(ctx, path: str, body: dict):
    time.sleep(3.2)  # backend giới hạn 20 lần ghi/phút
    r = ctx.request.post(API + path, data=body, headers={"Origin": BASE})
    if not r.ok:
        print("API FAIL", path, r.status, r.text()[:300])
    return r


def seed_history(ctx) -> None:
    """Tạo dữ liệu mẫu 13 ngày trước qua chính API backend (calo do backend tính)."""
    def food_id(q: str) -> int:
        r = ctx.request.get(API + "/foods/search", params={"q": q})
        return r.json()["items"][0]["id"]

    ids = {k: food_id(k) for k in ["Phở bò", "Cơm tấm", "Bún bò", "Bánh mì", "Ức gà", "Cơm trắng"]}
    menus = [
        [("Sáng", "Bánh mì", 200), ("Trưa", "Cơm tấm", 420), ("Tối", "Ức gà", 200), ("Tối", "Cơm trắng", 150)],
        [("Sáng", "Phở bò", 500), ("Trưa", "Bún bò", 550), ("Tối", "Ức gà", 180), ("Tối", "Cơm trắng", 180)],
        [("Sáng", "Bánh mì", 250), ("Trưa", "Cơm tấm", 380), ("Tối", "Phở bò", 450)],
    ]
    today = dt.date.today()
    weight = 69.4
    for back in range(13, 0, -1):
        day = today - dt.timedelta(days=back)
        if back in (9, 4):  # vài ngày bỏ trống cho tự nhiên
            continue
        grouped: dict[str, list] = {}
        for mt, name, g in menus[back % 3]:
            grouped.setdefault(mt, []).append({"food_id": ids[name], "estimated_gram": g, "eaten_ratio": 1.0})
        for mt, items in grouped.items():
            hour = {"Sáng": 7, "Trưa": 12, "Tối": 19}[mt]
            api_post(ctx, "/meals/log", {
                "meal_type": mt, "is_confirmed": True,
                "logged_at": dt.datetime.combine(day, dt.time(hour, 15)).isoformat(),
                "items": items,
            })
        if back % 2 == 1:
            weight -= 0.15
            api_post(ctx, "/weight", {"weight_kg": round(weight, 1), "logged_date": day.isoformat()})


def main() -> None:
    global T0
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--lang=vi-VN"])
        ctx = browser.new_context(
            viewport={"width": 1536, "height": 864}, device_scale_factor=1.25,
            record_video_dir=str(OUT / "vid"), record_video_size={"width": 1920, "height": 1080},
            locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh",
        )
        ctx.add_init_script(CURSOR_JS)
        page = ctx.new_page()
        T0 = time.time()
        page.set_default_timeout(30000)
        if FROM:
            goto(page, "/login")
            page.locator("input").nth(0).fill(USER)
            page.locator("input[type=password]").fill(PASSWORD)
            page.locator("button[type=submit]").click()
            page.wait_for_timeout(3000)

        if want("auth"):
            try:
                # ---------- AUTH ----------
                goto(page, "/register")
                page.mouse.move(768, 432)
                mark("scene:auth")
                page.wait_for_timeout(800)
                type_into(page, page.get_by_placeholder("Ví dụ: thanhdat25"), USER)
                type_into(page, page.get_by_placeholder("name@example.com"), EMAIL, delay=30)
                type_into(page, page.get_by_placeholder("Tối thiểu 8 ký tự, có chữ và số"), PASSWORD, delay=35)
                page.wait_for_timeout(500)
                type_into(page, page.get_by_placeholder("Nhập lại mật khẩu vừa đặt"), PASSWORD, delay=35)
                dbg(page, "register_filled")
                click(page, page.get_by_role("button", name="Đăng ký tài khoản"), highlight=True)
                cut_start()
                page.wait_for_url("**/onboarding", timeout=30000)
                wait_idle(page)
                cut_end()
                mark("end:auth")

            except Exception as exc:  # noqa: BLE001
                fail(page, "auth", exc)
        if want("onboarding"):
            try:
                # ---------- ONBOARDING SURVEY ----------
                mark("scene:survey")
                answers = [1, 1, 0, 1, 1, 1, 1, "allergy", 1, 0, "budget"]
                for a in answers:
                    page.wait_for_timeout(350)
                    if a == "allergy":
                        click(page, page.get_by_role("button", name="Không dị ứng gì"))
                    elif a == "budget":
                        click(page, page.get_by_role("button", name="80.000 đ"))
                        page.wait_for_timeout(400)
                        dbg(page, "survey_budget")
                        click(page, page.get_by_role("button", name="Hoàn tất"), highlight=True)
                    else:
                        click(page, page.locator("[role=radiogroup] button").nth(a), pause=0.25)
                cut_start()
                page.get_by_text("Hồ sơ ăn uống của bạn đã sẵn sàng").wait_for(timeout=60000)
                page.wait_for_timeout(500)
                cut_end()
                dbg(page, "survey_done")
                page.wait_for_timeout(2500)
                mark("end:survey")

            except Exception as exc:  # noqa: BLE001
                fail(page, "onboarding", exc)
        if want("goal"):
            try:
                # ---------- GOAL WIZARD ----------
                click(page, page.get_by_role("button", name="Tiếp tục thiết lập mục tiêu"))
                wait_idle(page)
                mark("scene:goal")
                page.wait_for_timeout(600)
                for ph, val in [("Ví dụ: 25", "21"), ("Ví dụ: 172", "170"), ("Ví dụ: 68.5", "68.5")]:
                    loc = page.get_by_placeholder(ph)
                    if loc.count():
                        type_into(page, loc, val, delay=70)
                dbg(page, "goal_step1")
                click(page, page.get_by_role("button", name="Tiếp tục"))
                page.wait_for_timeout(900)
                dbg(page, "goal_step2")
                # Chọn Giảm cân nếu có
                g = page.get_by_text("Giảm cân", exact=False)
                if g.count():
                    click(page, g.first)
                tw = page.get_by_placeholder("Ví dụ: 65.0")
                if tw.count() and tw.first.is_visible():
                    type_into(page, tw, "65", delay=80)
                page.wait_for_timeout(500)
                dbg(page, "goal_step2b")
                click(page, page.get_by_role("button", name="Tiếp tục"))
                page.wait_for_timeout(900)
                dbg(page, "goal_step3")
                smooth_scroll(page, 300)
                page.wait_for_timeout(700)
                click(page, page.get_by_role("button", name="Tiếp tục"))
                page.wait_for_timeout(900)
                dbg(page, "goal_step4")
                save_goal = page.get_by_role("button", name="Lưu mục tiêu dinh dưỡng")
                try:
                    save_goal.first.wait_for(state="visible", timeout=2500)
                    click(page, save_goal, highlight=True)
                except Exception:
                    pass
                cut_start()
                page.wait_for_timeout(1500)
                wait_idle(page, 800)
                cut_end()
                dbg(page, "goal_result")
                page.wait_for_timeout(1500)
                smooth_scroll(page, 350, steps=15)
                page.wait_for_timeout(2500)
                dbg(page, "goal_result2")
                mark("end:goal")

            except Exception as exc:  # noqa: BLE001
                fail(page, "goal", exc)
        if want("seed"):
            try:
                # ---------- SEED (không quay) ----------
                cut_start()
                seed_history(ctx)
                cut_end()

            except Exception as exc:  # noqa: BLE001
                fail(page, "seed", exc)
        if want("meal"):
            try:
                # ---------- MEAL PLAN + SHOPPING ----------
                goto(page, "/meal-plan")
                mark("scene:mealplan")
                page.wait_for_timeout(700)
                click(page, page.get_by_role("button", name="Tạo thực đơn"), highlight=True)
                cut_start()
                page.wait_for_timeout(2000)
                wait_idle(page, 500)
                cut_end()
                dbg(page, "mealplan")
                page.wait_for_timeout(1200)
                smooth_scroll(page, 400, steps=16)
                page.wait_for_timeout(1200)
                acc = page.get_by_role("button", name="Đồng ý tất cả")
                if acc.count():
                    click(page, acc, highlight=True)
                    wait_idle(page, 1200)
                dbg(page, "mealplan_accepted")
                mark("end:mealplan")

                goto(page, "/shopping")
                mark("scene:shopping")
                page.wait_for_timeout(1500)
                dbg(page, "shopping")
                smooth_scroll(page, 300)
                page.wait_for_timeout(1500)
                mark("end:shopping")

            except Exception as exc:  # noqa: BLE001
                fail(page, "meal", exc)
        if want("capture"):
            try:
                # ---------- CAPTURE (ảnh -> tick món trong thực đơn) ----------
                goto(page, "/capture")
                mark("scene:capture")
                page.wait_for_timeout(1200)
                dbg(page, "capture")
                # chọn món trong thực đơn có ảnh mẫu tương ứng trong data/benchmark
                import csv
                dish_img = {}
                with open(ROOT / "data/benchmark/benchmark_100_meals_unique_w6.csv", encoding="utf-8-sig") as f:
                    for row in csv.DictReader(f, delimiter=";"):
                        dish_img.setdefault(row["dish_name"].strip().lower(), row["image_filename"])
                btns = page.locator("button[aria-label^='Chụp ']")
                chosen, img = 0, "IMG001.png"
                for i in range(btns.count()):
                    dish = btns.nth(i).get_attribute("aria-label")[5:].strip().lower()
                    if dish in dish_img:
                        chosen, img = i, dish_img[dish]
                        print("capture match:", dish, img)
                        break
                with page.expect_file_chooser(timeout=10000) as fc:
                    click(page, btns.nth(chosen), highlight=True)
                fc.value.set_files(str(IMG_DIR / img))
                page.wait_for_timeout(1500)
                dbg(page, "capture_preview")
                note = page.get_by_placeholder("Ví dụ: ăn hết nửa phần", exact=False)
                type_into(page, note, "Ăn hết, hơi mặn", delay=40)
                page.wait_for_timeout(400)
                dbg(page, "capture_note")
                click(page, page.get_by_role("button", name="Lưu & tick"), highlight=True)
                wait_idle(page, 1500)
                dbg(page, "capture_saved")
                mark("end:capture")

            except Exception as exc:  # noqa: BLE001
                fail(page, "capture", exc)
        if want("manual"):
            try:
                # ---------- MANUAL + EDIT ----------
                goto(page, "/log-meal")
                mark("scene:manual")
                click(page, page.get_by_role("button", name="Bữa Tối"))
                search = page.get_by_placeholder("Nhập tên món", exact=False)
                type_into(page, search, "Cơm tấm", delay=90)
                cut_start()
                page.wait_for_timeout(1300)
                cut_end()
                dbg(page, "manual_search")
                click(page, page.get_by_role("option").first.or_(page.get_by_text("Cơm tấm sườn").first))
                page.wait_for_timeout(600)
                dbg(page, "manual_selected")
                click(page, page.get_by_role("button", name="Tiếp tục kiểm tra khẩu phần"))
                wait_idle(page, 1200)
                dbg(page, "review")
                mark("end:manual")

                mark("scene:edit")
                # sửa khẩu phần: ô nhập gam đầu tiên
                gram = page.locator("input[type=number]").first
                if gram.count():
                    type_into(page, gram, "300", delay=120)
                    page.wait_for_timeout(1500)
                dbg(page, "review_gram")
                add = page.get_by_role("button", name="Thêm món khác")
                if add.count():
                    click(page, add)
                    type_into(page, page.get_by_placeholder("Gõ tên món cần thêm", exact=False), "Nước mắm", delay=90)
                    page.wait_for_timeout(1300)
                    dbg(page, "review_add_search")
                    click(page, page.get_by_role("option").filter(has_text="Nước mắm pha").first)
                    page.wait_for_timeout(1200)
                    g2 = page.locator("input[type=number]").nth(1)
                    if g2.count():
                        type_into(page, g2, "30", delay=120)
                    page.wait_for_timeout(1800)
                dbg(page, "review_added")
                smooth_scroll(page, 400)
                page.wait_for_timeout(1200)
                dbg(page, "review_bottom")
                confirm = page.get_by_role("button", name="Xác nhận", exact=False)
                click(page, confirm.last, highlight=True)
                wait_idle(page, 1500)
                dbg(page, "saved")
                page.wait_for_timeout(1500)
                mark("end:edit")

            except Exception as exc:  # noqa: BLE001
                fail(page, "manual", exc)
        if want("dashboard"):
            try:
                # ---------- DASHBOARD ----------
                goto(page, "/")
                mark("scene:dashboard")
                page.wait_for_timeout(1800)
                dbg(page, "dash")
                smooth_scroll(page, 450, steps=18)
                page.wait_for_timeout(1500)
                smooth_scroll(page, 450, steps=18)
                page.wait_for_timeout(1500)
                dbg(page, "dash2")
                page.mouse.wheel(0, -3000)
                page.wait_for_timeout(600)
                mark("end:dashboard")

            except Exception as exc:  # noqa: BLE001
                fail(page, "dashboard", exc)
        if want("chat"):
            try:
                # ---------- CHAT ----------
                mark("scene:chat")
                click(page, page.get_by_role("button", name="Trợ lý AI"), highlight=True)
                page.wait_for_timeout(1500)
                dbg(page, "chat_open")
                questions = [
                    "Hôm nay mình còn bao nhiêu calo?",
                    "Gợi ý bữa tối dưới 40k cho sinh viên",
                    "Ghi giúp mình 1 tô bún bò",
                    "Món nào lành mạnh hơn để thay cơm tấm sườn?",
                    "Tổng kết tiến độ tuần này của mình",
                ]
                box = page.get_by_placeholder("Nhập câu hỏi hoặc món ăn...")
                for i, q in enumerate(questions):
                    mark(f"chat_q{i}")
                    type_into(page, box, q, delay=35)
                    page.keyboard.press("Enter")
                    cut_start()
                    # chờ phản hồi xong: ô nhập lại sẵn sàng & không còn typing indicator
                    wait_chat(page)
                    for _retry in range(2):
                        again = page.get_by_role("button", name="Gửi lại")
                        if not (again.count() and again.last.is_visible()):
                            break
                        print("chat retry", i, flush=True)
                        again.last.click()
                        wait_chat(page)
                    page.wait_for_timeout(400)
                    cut_end()
                    dbg(page, f"chat_a{i}")
                    # cuộn để đọc câu trả lời
                    page.wait_for_timeout(3500)
                    if i == 2:
                        card = page.get_by_label("Thẻ xác nhận bữa ăn")
                        if card.count():
                            highlight(page, card.last, 1800)
                            click(page, page.get_by_role("button", name="Xác nhận lưu").last, highlight=True)
                            wait_idle(page, 1500)
                            dbg(page, "chat_confirmed")
                            page.wait_for_timeout(2000)
                mark("end:chat")
                page.keyboard.press("Escape")
                page.wait_for_timeout(500)

            except Exception as exc:  # noqa: BLE001
                fail(page, "chat", exc)
        if want("progress"):
            try:
                # ---------- PROGRESS ----------
                goto(page, "/")
                mark("scene:progress")
                page.wait_for_timeout(500)
                wt = page.get_by_text("Xu hướng Cân nặng")
                if wt.count():
                    move_to(page, wt.first)
                    smooth_scroll(page, 600, steps=18)
                page.wait_for_timeout(800)
                b30 = page.get_by_role("button", name="30 ngày")
                if b30.count():
                    click(page, b30)
                page.wait_for_timeout(2200)
                dbg(page, "progress")
                smooth_scroll(page, 400)
                page.wait_for_timeout(1500)
                mark("end:progress")

                goto(page, "/weekly-recap")
                mark("scene:weekly")
                page.wait_for_timeout(1800)
                dbg(page, "weekly")
                smooth_scroll(page, 450, steps=16)
                page.wait_for_timeout(1800)
                mark("end:weekly")

            except Exception as exc:  # noqa: BLE001
                fail(page, "progress", exc)
        if want("habits"):
            try:
                # ---------- HABITS ----------
                goto(page, "/habits")
                mark("scene:habits")
                page.wait_for_timeout(1800)
                dbg(page, "habits")
                smooth_scroll(page, 400, steps=16)
                page.wait_for_timeout(1800)
                mark("end:habits")

            except Exception as exc:  # noqa: BLE001
                fail(page, "habits", exc)
        if want("monthly"):
            try:
                # ---------- MONTHLY REPORT ----------
                goto(page, "/monthly-report")
                mark("scene:report")
                page.wait_for_timeout(1200)
                dbg(page, "report_cur")
                prev = page.get_by_role("button", name="Tháng trước")
                if prev.count():
                    click(page, prev)
                    cut_start()
                    page.wait_for_timeout(1000)
                    wait_idle(page, 800)
                    cut_end()
                dbg(page, "report")
                page.wait_for_timeout(1500)
                smooth_scroll(page, 450, steps=16)
                page.wait_for_timeout(1800)
                smooth_scroll(page, 450, steps=16)
                page.wait_for_timeout(1500)
                mark("end:report")

            except Exception as exc:  # noqa: BLE001
                fail(page, "monthly", exc)
        if want("extras:"):
            try:
                # ---------- EXTRAS: journey, rewards, friends ----------
                for path, name in [("/journey", "journey"), ("/rewards", "rewards"), ("/friends", "friends")]:
                    goto(page, path)
                    mark(f"scene:{name}")
                    page.wait_for_timeout(1600)
                    dbg(page, name)
                    smooth_scroll(page, 300)
                    page.wait_for_timeout(900)
                    mark(f"end:{name}")

            except Exception as exc:  # noqa: BLE001
                fail(page, "extras:", exc)
        mark("end_all")
        video = page.video
        ctx.close()
        browser.close()
        shutil.move(video.path(), OUT / "raw.webm")
    (OUT / "marks.json").write_text(json.dumps(marks, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    finally:
        (OUT / "marks.json").write_text(json.dumps(marks, ensure_ascii=False, indent=1), encoding="utf-8")
