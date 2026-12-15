"""Quay video demo NutriSnap trên app ANDROID (Capacitor) chạy trong emulator.

Điều khiển WebView của app qua Chrome DevTools (adb forward), quay màn hình máy bằng `adb screenrecord`.
Yêu cầu: emulator đang chạy, đã cài APK debug (npm run android:lan + gradlew assembleDebug), app đang mở.
Chạy: python scripts/demo_video/record_android.py <username> <out_dir> [--debug] [--from=<cảnh>]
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

import re
import subprocess
import threading

BASE = "http://10.0.2.2"          # origin của WebView trong app (Capacitor, chế độ LAN debug)
API = "http://localhost:8000/api/v1"  # backend nhìn từ PC (để tạo dữ liệu mẫu)
ADB = str(Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk/platform-tools/adb.exe")
CDP_PORT = 9333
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
    st.textContent = `#__demo_cursor{display:none;position:fixed;left:0;top:0;width:28px;height:28px;z-index:2147483647;pointer-events:none;transition:transform .05s linear;}
      .__demo_ripple{position:fixed;width:56px;height:56px;margin:-28px 0 0 -28px;border-radius:50%;border:4px solid rgba(255,140,0,.9);background:rgba(255,170,0,.25);z-index:2147483646;pointer-events:none;animation:__rp .6s ease-out forwards}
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
        png = subprocess.run([ADB, "exec-out", "screencap", "-p"], capture_output=True).stdout
        (OUT / "dbg" / f"{_dbg_n:02d}_{name}.png").write_bytes(png)


def ui_nodes() -> list[tuple[str, tuple[int, int]]]:
    subprocess.run([ADB, "shell", "uiautomator", "dump", "/sdcard/ui.xml"], capture_output=True)
    xml = subprocess.run([ADB, "shell", "cat", "/sdcard/ui.xml"], capture_output=True, text=True, encoding="utf-8").stdout
    out = []
    for label, x1, y1, x2, y2 in re.findall(
            r'(?:text|content-desc)="([^"]+)"[^>]*?bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml):
        out.append((label, ((int(x1) + int(x2)) // 2, (int(y1) + int(y2)) // 2)))
    return out


def wait_ui(label: str, timeout: float) -> tuple[int, int]:
    end = time.time() + timeout
    while time.time() < end:
        for lb, xy in ui_nodes():
            if lb == label:
                return xy
        time.sleep(0.8)
    raise TimeoutError(f"Không thấy '{label}' trên màn hình Android")


def tap_ui(label: str) -> None:
    x, y = wait_ui(label, 10)
    subprocess.run([ADB, "shell", "input", "tap", str(x), str(y)])


def live_page(browser):
    """WebView có thể có nhiều page (page rỗng còn sót); lấy page đang hiển thị."""
    for _ in range(20):
        for c in browser.contexts:
            for pg in c.pages:
                try:
                    if pg.evaluate("innerHeight") > 0:
                        pg.set_default_timeout(30000)
                        return pg
                except Exception:
                    pass
        time.sleep(0.5)
    raise RuntimeError("Không tìm thấy WebView đang hiển thị")


def cut_start() -> None:
    mark("cut_start")


def cut_end() -> None:
    mark("cut_end")


def hide_dev_badge(page: Page) -> None:
    page.evaluate("""() => { for (const el of document.querySelectorAll('div,span')) {
        if (el.children.length===0 && /AI trực tuyến|API/.test(el.textContent||'') && getComputedStyle(el.closest('*')).position) {
          let n = el; while (n && getComputedStyle(n).position !== 'fixed') n = n.parentElement;
          if (n && n !== document.body) n.style.display='none'; } } }""")


def move_to(page: Page, loc, steps: int = 8) -> tuple[float, float]:
    loc.evaluate("e => e.scrollIntoView({block: 'center', inline: 'nearest'})")
    page.wait_for_timeout(350)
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
    x, y = move_to(page, loc, steps=1)
    page.mouse.click(x, y)
    if highlight:
        try:
            loc.evaluate("e => e.classList.remove('__demo_hl')")
        except Exception:
            pass


def type_into(page: Page, loc, text: str, delay: int = 45, clear: bool = True) -> None:
    loc = loc.first
    click(page, loc, pause=0.15)
    loc.focus()
    if clear:
        loc.fill("")
    page.keyboard.type(text, delay=delay)


def highlight(page: Page, loc, ms: int = 1400) -> None:
    loc = loc.first
    try:
        move_to(page, loc, steps=6)
        loc.evaluate("e => e.classList.add('__demo_hl')")
        page.wait_for_timeout(ms)
        loc.evaluate("e => e.classList.remove('__demo_hl')")
    except Exception as exc:  # noqa: BLE001
        print("highlight fail", exc)


def smooth_scroll(page: Page, dy: int, steps: int = 12, wait: int = 40) -> None:
    page.evaluate("dy => window.scrollBy({top: dy, behavior: 'smooth'})", dy)
    page.wait_for_timeout(steps * wait + 300)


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


NAV = {"/": "Tổng quan", "/habits": "Thói quen", "/capture": "Chụp ảnh", "/goal-setup": "Mục tiêu", "/meal-plan": "Thực đơn"}


def goto(page: Page, path: str) -> None:
    """Ưu tiên chạm thanh điều hướng dưới như người dùng thật; màn khác thì mở theo đường dẫn."""
    label = NAV.get(path)
    link = page.locator("nav a, a").filter(has_text=label).last if label else None
    if link is not None and link.count() and link.is_visible():
        click(page, link, pause=0.2)
        wait_idle(page, 600)
    else:
        page.goto(BASE + path)
        page.evaluate(CURSOR_JS)
        wait_idle(page, 600)


class ScreenRecorder:
    """Ghi màn hình emulator thành nhiều đoạn (screenrecord giới hạn 3 phút/đoạn)."""

    def __init__(self) -> None:
        self.parts: list[tuple[str, float]] = []
        self.stop_flag = False
        self.proc = None
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        n = 0
        while not self.stop_flag:
            remote = f"/sdcard/demo_part{n:02d}.mp4"
            self.proc = subprocess.Popen([ADB, "shell", "screenrecord", "--bit-rate", "16000000",
                                          "--size", "1080x2340", "--time-limit", "170", remote])
            self.parts.append((remote, time.time() - T0 + 0.4))
            self.proc.wait()
            n += 1

    def start(self) -> None:
        self.thread.start()
        time.sleep(1.5)

    def stop(self) -> None:
        self.stop_flag = True
        subprocess.run([ADB, "shell", "pkill", "-INT", "screenrecord"])
        self.thread.join(timeout=20)
        time.sleep(2)
        for i, (remote, _) in enumerate(self.parts):
            subprocess.run([ADB, "pull", remote, str(OUT / f"part{i:02d}.mp4")], capture_output=True)
            subprocess.run([ADB, "shell", "rm", remote])
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        lst = []
        for i, (_, st) in enumerate(self.parts):
            nxt = self.parts[i + 1][1] if i + 1 < len(self.parts) else None
            src = OUT / f"part{i:02d}.mp4"
            norm = OUT / f"norm{i:02d}.mp4"
            vf = "fps=30,tpad=stop_mode=clone:stop_duration=" + ("60" if nxt is None else "30")
            vf += f",trim=duration={nxt - st:.3f}" if nxt else ""
            if i == 0 and st > 0:
                vf = f"tpad=start_mode=clone:start_duration={st:.3f}," + vf
            subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, "-an",
                            "-c:v", "libx264", "-crf", "14", "-preset", "fast", str(norm)], check=True)
            lst.append(f"file '{norm.name}'\n")
        (OUT / "parts.txt").write_text("".join(lst), encoding="utf-8")
        (OUT / "parts.json").write_text(json.dumps(self.parts), encoding="utf-8")
        subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "parts.txt",
                        "-c", "copy", "raw.mp4"], cwd=OUT, check=True)


def api_post(api, path: str, body: dict):
    time.sleep(3.2)  # backend giới hạn 20 lần ghi/phút
    r = api.post(API + path, data=body)
    if not r.ok:
        print("API FAIL", path, r.status, r.text()[:300])
    return r


def seed_history(ctx) -> None:
    """Tạo dữ liệu mẫu 13 ngày trước qua chính API backend (calo do backend tính)."""
    def food_id(q: str) -> int:
        r = ctx.get(API + "/foods/search", params={"q": q})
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
        socket = re.search(r"webview_devtools_remote_\d+", subprocess.run(
            [ADB, "shell", "cat", "/proc/net/unix"], capture_output=True, text=True).stdout).group(0)
        subprocess.run([ADB, "forward", f"tcp:{CDP_PORT}", f"localabstract:{socket}"], check=True)
        browser = p.chromium.connect_over_cdp(f"http://localhost:{CDP_PORT}")
        page = live_page(browser)
        ctx = page.context
        ctx.add_init_script(CURSOR_JS)
        api = p.request.new_context(extra_http_headers={"Origin": "http://localhost:5173"})
        page.set_default_timeout(30000)
        # bắt đầu từ trạng thái đăng xuất
        ctx.clear_cookies()
        page.evaluate("() => { try { localStorage.clear(); sessionStorage.clear(); } catch (e) {} }")
        page.goto(BASE + ("/login" if FROM else "/register"))
        page.evaluate(CURSOR_JS)
        wait_idle(page, 1500)
        T0 = time.time()
        rec = ScreenRecorder()
        rec.start()
        if FROM:
            goto(page, "/login")
            page.locator("input").nth(0).fill(USER)
            page.locator("input[type=password]").fill(PASSWORD)
            page.locator("button[type=submit]").click()
            page.wait_for_timeout(3000)

        if want("auth"):
            try:
                # ---------- AUTH ----------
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
                api.post(API + "/auth/login", data={"username": USER, "password": PASSWORD})
                seed_history(api)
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
                btns = page.locator("button[aria-label^='Chụp ']")
                click(page, btns.first, highlight=True)
                # app camera native của Android mở ra (Capacitor Camera)
                wait_ui("Shutter", 20)
                page.wait_for_timeout(1200)
                tap_ui("Shutter")
                wait_ui("Done", 15)
                page.wait_for_timeout(900)
                tap_ui("Done")
                cut_start()
                page.wait_for_timeout(2500)
                page = live_page(browser)
                page.get_by_placeholder("Ví dụ: ăn hết nửa phần", exact=False).wait_for(timeout=20000)
                cut_end()
                page.wait_for_timeout(800)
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
                page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                page.wait_for_timeout(600)
                mark("end:dashboard")

            except Exception as exc:  # noqa: BLE001
                fail(page, "dashboard", exc)
        if want("chat"):
            try:
                # ---------- CHAT ----------
                mark("scene:chat")
                click(page, page.get_by_role("button", name="Mở trợ lý ảo AI"), highlight=True)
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
        rec.stop()
        browser.close()
    (OUT / "marks.json").write_text(json.dumps(marks, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    finally:
        (OUT / "marks.json").write_text(json.dumps(marks, ensure_ascii=False, indent=1), encoding="utf-8")
