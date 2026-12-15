"""Quay video demo NutriSnap (bản 2) trên app Android chạy trong emulator, theo từng "take".

Mỗi take quay riêng (adb screenrecord) và ghi mốc nhịp "b:<id>" cho từng dòng phụ đề, để build_v2.py
ghép đúng lời với thao tác. Các đoạn chờ (AI trả lời, tải trang, đổi giờ máy) được đánh dấu cut_start/cut_end.

Chạy:  python scripts/demo_video/record_v2.py <take> <out_root> [--debug]
  take: register | notif_new | signin | notif_logged | dashboard | mealplan | cook | chat | stats | social
Biến môi trường:
  DEMO_USER / DEMO_PASSWORD   tài khoản mới tạo trong video (mật khẩu thử nghiệm)
  ADMIN_USER / ADMIN_PASSWORD tài khoản admin tạm (scripts/create_admin.py)
Tài khoản demo có dữ liệu 30 ngày: office_user (scripts/seed_demo_accounts.py, mật khẩu mẫu trong script đó).

Cảnh thông báo nhắc bữa đổi giờ hệ thống của máy giả lập qua Cài đặt > Ngày & giờ (không sửa code app).
"""

from __future__ import annotations

import json
from contextlib import contextmanager
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = "http://10.0.2.2"
ADB = str(Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk/platform-tools/adb.exe")
SERIAL = os.environ.get("ANDROID_SERIAL", "emulator-5556")
A = [ADB, "-s", SERIAL]
CDP_PORT = 9333
TAKE = sys.argv[1]
OUT = Path(sys.argv[2]) / TAKE
DEBUG = "--debug" in sys.argv
SEED_USER, SEED_PASSWORD = "minh_demo", "NutriSnap123"   # nạp bằng scripts/seed_test_account.py (đổi tên tài khoản)
BUDDY_USER = "lan_demo"                                  # bạn đồng hành của minh_demo (cùng script, cùng mật khẩu mẫu)
API = "http://127.0.0.1:8000/api/v1"

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "dbg").mkdir(exist_ok=True)
marks: list[tuple[str, float]] = []
T0 = time.time()
_dbg_n = 0

CURSOR_JS = r"""
(() => {
  const install = () => {
    if (document.getElementById('__demo_cursor')) return;
    const st = document.createElement('style');
    st.textContent = `#__demo_cursor{position:fixed;left:0;top:0;width:30px;height:30px;z-index:2147483647;pointer-events:none;will-change:transform;transition:transform .32s ease-in-out;}
      .__demo_ripple{position:fixed;width:64px;height:64px;margin:-32px 0 0 -32px;border-radius:50%;border:4px solid rgba(255,140,0,.95);background:rgba(255,170,0,.28);z-index:2147483646;pointer-events:none;animation:__rp .65s ease-out forwards}
      @keyframes __rp{from{transform:scale(.3);opacity:1}to{transform:scale(1.7);opacity:0}}
      .__demo_hl{outline:4px solid #ff8c00 !important;outline-offset:4px !important;border-radius:12px;transition:outline .2s}
      .fixed.bottom-2.right-2.font-mono{display:none !important}`;
    document.documentElement.appendChild(st);
    const c = document.createElement('div');
    c.id = '__demo_cursor';
    c.innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24"><path d="M3 2l7 19 2.6-7.4L20 11z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.documentElement.appendChild(c);
    const p = JSON.parse(sessionStorage.getItem('__cur') || '[300,500]');
    c.style.transform = `translate(${p[0]}px,${p[1]}px)`;
  };
  document.addEventListener('mousemove', e => {
    install();
    const c = document.getElementById('__demo_cursor');
    c.style.transform = `translate(${e.clientX}px,${e.clientY}px)`;
    clearTimeout(window.__cs); window.__cs = setTimeout(() => sessionStorage.setItem('__cur', JSON.stringify([e.clientX, e.clientY])), 400);
  }, true);
  document.addEventListener('mousedown', e => {
    const r = document.createElement('div'); r.className='__demo_ripple';
    r.style.left = e.clientX+'px'; r.style.top = e.clientY+'px';
    document.documentElement.appendChild(r); setTimeout(()=>r.remove(), 750);
  }, true);
  if (document.readyState !== 'loading') install(); else document.addEventListener('DOMContentLoaded', install);
})();
"""


# ---------------------------------------------------------------- mốc & tiện ích
def now() -> float:
    return time.time() - T0


def mark(name: str) -> None:
    marks.append((name, round(now(), 3)))
    print(f"[{now():7.2f}] {name}", flush=True)


def beat(name: str) -> None:
    mark(f"b:{name}")


def cut_start() -> None:
    mark("cut_start")


def cut_end() -> None:
    mark("cut_end")


@contextmanager
def no_stall(expected: float):
    """Máy ảo đôi khi đứng hình khi nhận thao tác: thao tác lâu bất thường thì đánh dấu cắt đoạn đứng hình."""
    t0 = now()
    yield
    t1 = now()
    last = next((n for n, _ in reversed(marks) if n.startswith("cut_")), "cut_end")
    if last != "cut_start" and t1 - t0 > expected + 1.2:
        marks.append(("cut_start", round(t0 + expected, 3)))
        marks.append(("cut_end", round(t1 - 0.2, 3)))
        print(f"[{t1:7.2f}] stall {t1 - t0:.1f}s", flush=True)


def sh(*args: str) -> str:
    return subprocess.run([*A, "shell", *args], capture_output=True, text=True, encoding="utf-8").stdout


def dbg(name: str) -> None:
    global _dbg_n
    if DEBUG:
        _dbg_n += 1
        png = subprocess.run([*A, "exec-out", "screencap", "-p"], capture_output=True).stdout
        (OUT / "dbg" / f"{_dbg_n:02d}_{name}.png").write_bytes(png)


def ui() -> list[dict]:
    sh("uiautomator", "dump", "/sdcard/u.xml")
    x = sh("cat", "/sdcard/u.xml")
    out = []
    for m in re.finditer(r"<node [^>]*>", x):
        n = m.group(0)

        def g(k: str) -> str:
            r = re.search(k + r'="([^"]*)"', n)
            return r.group(1) if r else ""
        b = list(map(int, re.findall(r"\d+", g("bounds"))))
        out.append({"text": g("text"), "desc": g("content-desc"), "id": g("resource-id"), "b": b,
                    "c": ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2) if len(b) == 4 else None})
    return out


def find(label: str, nodes: list[dict] | None = None, contains: bool = False) -> dict | None:
    for n in nodes if nodes is not None else ui():
        vals = (n["text"], n["desc"], n["id"])
        if (contains and any(label in v for v in vals)) or (not contains and label in vals):
            return n
    return None


def wait_find(label: str, timeout: float = 15, contains: bool = False) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        n = find(label, contains=contains)
        if n:
            return n
        time.sleep(0.7)
    raise TimeoutError(f"không thấy '{label}' trên màn hình")


def tap(xy) -> None:
    sh("input", "tap", str(xy[0]), str(xy[1]))


def set_time(h24: int, m: int) -> str:
    """Đặt giờ máy giả lập qua Cài đặt > Ngày & giờ (máy không root nên không dùng lệnh date được)."""
    sh("cmd", "statusbar", "collapse")
    sh("am", "force-stop", "com.android.settings")
    sh("am", "start", "-a", "android.settings.DATE_SETTINGS")
    tap(wait_find("Time")["c"])
    time.sleep(1.2)
    n = ui()
    if not find("android:id/input_mode", n):
        tap(find("android:id/toggle_mode", n)["c"])
        time.sleep(1)
    for fid, val in (("android:id/input_hour", str(h24 % 12 or 12)), ("android:id/input_minute", f"{m:02d}")):
        tap(wait_find(fid)["c"])
        time.sleep(0.4)
        sh("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL", "KEYCODE_DEL")
        sh("input", "text", val)
        time.sleep(0.4)
    want = "AM" if h24 < 12 else "PM"
    sp = find("android:id/text1")
    if sp and sp["text"] != want:
        tap(sp["c"])
        time.sleep(0.8)
        tap(wait_find(want)["c"])
        time.sleep(0.6)
    tap(wait_find("android:id/button1")["c"])
    time.sleep(1)
    sh("am", "force-stop", "com.android.settings")
    return sh("date").strip()


def notif_ids() -> set[str]:
    """Mã các thông báo NutriSnap đang hiện (id riêng cho từng ngày + bữa)."""
    d = sh("dumpsys", "notification", "--noredact")
    return set(re.findall(r"pkg=com\.nutrisnap\.app user=\S+ id=(\d+)", d))


def notif_titles() -> list[str]:
    return sorted(notif_ids())


def wait_notif(seen: set[str], timeout: float = 150) -> set[str]:
    end = time.time() + timeout
    while time.time() < end:
        ids = notif_ids()
        if ids - seen:
            return ids
        time.sleep(1.5)
    raise TimeoutError("không thấy thông báo nhắc bữa")


def show_shade() -> None:
    """Kéo thanh thông báo xuống và mở rộng thông báo NutriSnap mới nhất cho dễ đọc."""
    sh("cmd", "statusbar", "expand-notifications")
    time.sleep(1.0)
    n = ui()
    silent = find("Clear all silent notifications", n)
    if silent:
        tap(silent["c"])
        time.sleep(0.8)
        n = ui()
    exp = sorted((x for x in n if x["desc"] == "Expand" and x["c"]), key=lambda x: x["c"][1])
    if exp:
        tap(exp[0]["c"])
        time.sleep(0.6)


def clear_notifications() -> None:
    sh("cmd", "statusbar", "expand-notifications")
    time.sleep(1.2)
    n = find("Clear all")
    if n:
        tap(n["c"])
        time.sleep(0.8)
    sh("cmd", "statusbar", "collapse")


# ---------------------------------------------------------------- WebView
def live_page(browser):
    for _ in range(40):
        for c in browser.contexts:
            for pg in c.pages:
                try:
                    if pg.evaluate("innerHeight") > 0:
                        pg.set_default_timeout(30000)
                        return pg
                except Exception:
                    pass
        time.sleep(0.5)
    raise RuntimeError("không tìm thấy WebView đang hiển thị")


def connect(p):
    socket = None
    for _ in range(30):
        m = re.search(r"webview_devtools_remote_\d+", sh("cat", "/proc/net/unix"))
        if m:
            socket = m.group(0)
            break
        time.sleep(1)
    subprocess.run([*A, "forward", f"tcp:{CDP_PORT}", f"localabstract:{socket}"], check=True, capture_output=True)
    browser = p.chromium.connect_over_cdp(f"http://localhost:{CDP_PORT}")
    page = live_page(browser)
    page.context.add_init_script(CURSOR_JS)
    page.evaluate(CURSOR_JS)
    return browser, page


def open_app() -> None:
    sh("monkey", "-p", "com.nutrisnap.app", "1")


def restart_app() -> None:
    """Tắt hẳn rồi mở lại app: khi khởi động app lên lại lịch nhắc theo giờ hiện tại của máy
    (mở lại từ nền thì WebView không báo visibilitychange nên lịch nhắc không được làm mới)."""
    sh("am", "force-stop", "com.nutrisnap.app")
    open_app()
    time.sleep(10)


PW = None
BROWSER = None


def reconnect():
    global BROWSER
    BROWSER, page = connect(PW)
    return page


def move_to(page: Page, loc, steps: int = 6) -> tuple[float, float]:
    with no_stall(0.9):
        loc.evaluate("e => e.scrollIntoView({block: 'center', inline: 'nearest'})")
        page.wait_for_timeout(350)
        box = loc.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(x, y)           # một sự kiện; con trỏ lướt tới bằng CSS transition
        page.wait_for_timeout(340 if steps > 1 else 60)
    return x, y


def click(page: Page, loc, pause: float = 0.35, highlight: bool = False) -> None:
    loc = loc.first if hasattr(loc, "first") else loc
    loc.wait_for(state="visible", timeout=30000)
    move_to(page, loc)
    with no_stall(1.0):
        if highlight:
            # tự tắt khung đánh dấu sau 1,5 s (kể cả khi trang đang bận)
            loc.evaluate("e => { e.classList.add('__demo_hl'); setTimeout(() => e.classList.remove('__demo_hl'), 1500); }")
            page.wait_for_timeout(550)
        page.wait_for_timeout(int(pause * 1000))
    x, y = move_to(page, loc, steps=1)
    with no_stall(0.3):
        page.mouse.click(x, y)


def type_into(page: Page, loc, text: str, delay: int = 45, clear: bool = True) -> None:
    loc = loc.first
    click(page, loc, pause=0.15)
    loc.focus()
    if clear:
        loc.fill("")
    if loc.get_attribute("type") == "password":
        # WebView hiện ký tự vừa gõ trong ô mật khẩu: điền dần giá trị để chỉ thấy dấu chấm
        for i in range(1, len(text) + 1):
            loc.evaluate("(e, v) => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(e, v);"
                         " e.dispatchEvent(new Event('input', {bubbles: true})); }", text[:i])
            page.wait_for_timeout(delay)
        return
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


def scroll(page: Page, dy: int, wait: int = 900) -> None:
    page.evaluate("dy => window.scrollBy({top: dy, behavior: 'smooth'})", dy)
    page.wait_for_timeout(wait)


def wait_idle(page: Page, extra: int = 300) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=20000)
    except Exception:
        pass
    page.wait_for_timeout(extra)


def go(page: Page, path: str) -> None:
    page.goto(BASE + path)
    page.evaluate(CURSOR_JS)
    wait_idle(page, 700)


NAV = {"/": "Tổng quan", "/habits": "Thói quen", "/capture": "Chụp ảnh", "/meal-plan": "Thực đơn"}


def nav(page: Page, path: str) -> None:
    """Chạm thanh điều hướng dưới như người dùng thật; màn khác thì mở theo đường dẫn."""
    label = NAV.get(path)
    link = page.locator("nav a, a").filter(has_text=label).last if label else None
    if link is not None and link.count() and link.is_visible():
        click(page, link, pause=0.2)
        wait_idle(page, 700)
    else:
        go(page, path)


def logout(page: Page) -> None:
    click(page, page.get_by_role("button", name=re.compile("^Tài khoản")), highlight=True)
    page.wait_for_timeout(700)
    click(page, page.get_by_role("button", name="Đăng xuất").last, highlight=True)
    page.wait_for_url("**/login", timeout=20000)
    wait_idle(page, 500)


def login(page: Page, user: str, password: str, delay: int = 60) -> None:
    type_into(page, page.locator("input").first, user, delay=delay)
    type_into(page, page.locator("input[type=password]"), password, delay=delay)
    page.wait_for_timeout(400)
    click(page, page.locator("button[type=submit]"), highlight=True)


def wait_chat(page: Page) -> None:
    page.wait_for_timeout(1500)
    page.wait_for_function(
        "() => { const t=document.querySelector('textarea[placeholder^=\"Nhập câu hỏi\"]');"
        " return t && !t.disabled && !document.querySelector('[aria-label=\"Hủy yêu cầu đang gửi\"]'); }",
        timeout=180000,
    )


def chat_show_latest(page: Page, question: str) -> None:
    """Cuộn khung hội thoại để câu hỏi vừa gửi nằm trên cùng, ngay dưới là câu trả lời mới."""
    page.evaluate("""(q) => {
      const box = document.querySelector('[aria-label="Hội thoại với trợ lý"]');
      if (!box) return;
      const nodes = [...box.querySelectorAll('*')].filter(e => e.children.length === 0 && (e.textContent || '').trim() === q);
      const el = nodes[nodes.length - 1];
      if (!el) { box.scrollTo({top: box.scrollHeight, behavior: 'smooth'}); return; }
      const top = el.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - 12;
      box.scrollTo({top, behavior: 'smooth'});
    }""", question)


def chat_scroll_by(page: Page, dy: int) -> None:
    page.evaluate("""(dy) => { const box = document.querySelector('[aria-label="Hội thoại với trợ lý"]');
      if (box) box.scrollBy({top: dy, behavior: 'smooth'}); }""", dy)


# ---------------------------------------------------------------- recorder
class ScreenRecorder:
    def __init__(self) -> None:
        self.parts: list[tuple[str, float]] = []
        self.stop_flag = False
        self.proc = None
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        n = 0
        while not self.stop_flag:
            remote = f"/sdcard/v2_{TAKE}_{n:02d}.mp4"
            self.proc = subprocess.Popen([*A, "shell", "screenrecord", "--bit-rate", "16000000",
                                          "--size", "1080x2340", "--time-limit", "175", remote])
            self.parts.append((remote, now() + 0.4))
            self.proc.wait()
            n += 1

    def start(self) -> None:
        self.thread.start()
        time.sleep(1.5)

    def stop(self) -> None:
        self.stop_flag = True
        time.sleep(1.0)
        subprocess.run([*A, "shell", "pkill", "-INT", "screenrecord"])
        self.thread.join(timeout=20)
        time.sleep(2)
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        lst = []
        for i, (remote, st) in enumerate(self.parts):
            src, norm = OUT / f"part{i:02d}.mp4", OUT / f"norm{i:02d}.mp4"
            subprocess.run([*A, "pull", remote, str(src)], capture_output=True)
            subprocess.run([*A, "shell", "rm", remote])
            if not src.exists() or src.stat().st_size < 1000:
                continue
            nxt = self.parts[i + 1][1] if i + 1 < len(self.parts) else None
            vf = "fps=30,tpad=stop_mode=clone:stop_duration=" + ("60" if nxt is None else "30")
            vf += f",trim=duration={nxt - st:.3f}" if nxt else ""
            if not lst and st > 0:
                vf = f"tpad=start_mode=clone:start_duration={st:.3f}," + vf
            subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, "-an",
                            "-c:v", "libx264", "-crf", "14", "-preset", "fast", str(norm)], check=True)
            lst.append(f"file '{norm.name}'\n")
        (OUT / "parts.txt").write_text("".join(lst), encoding="utf-8")
        (OUT / "parts.json").write_text(json.dumps(self.parts), encoding="utf-8")
        subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "parts.txt",
                        "-c", "copy", "raw.mp4"], cwd=OUT, check=True)


# ---------------------------------------------------------------- takes
def take_register(page: Page, browser) -> Page:
    user, pw = os.environ["DEMO_USER"], os.environ["DEMO_PASSWORD"]
    beat("a_create")
    page.wait_for_timeout(700)
    type_into(page, page.get_by_placeholder("Ví dụ: thanhdat25"), user)
    type_into(page, page.get_by_placeholder("name@example.com"), f"{user}@nutrisnap.app", delay=30)
    beat("a_password")
    type_into(page, page.get_by_placeholder("Tối thiểu 8 ký tự, có chữ và số"), pw, delay=90)
    page.wait_for_timeout(700)
    type_into(page, page.get_by_placeholder("Nhập lại mật khẩu vừa đặt"), pw, delay=45)
    page.wait_for_timeout(600)
    dbg("register_filled")
    click(page, page.get_by_role("button", name="Đăng ký tài khoản"), highlight=True)
    cut_start()
    page.wait_for_url("**/onboarding", timeout=30000)
    wait_idle(page)
    cut_end()
    beat("a_survey")
    answers = [1, 1, 0, 1, 1, 1, 1, "allergy", 1, 0, "budget"]
    for a in answers:
        page.wait_for_timeout(300)
        if a == "allergy":
            click(page, page.get_by_role("button", name="Không dị ứng gì"))
        elif a == "budget":
            click(page, page.get_by_role("button", name="80.000 đ"))
            page.wait_for_timeout(400)
            click(page, page.get_by_role("button", name="Hoàn tất"), highlight=True)
        else:
            click(page, page.locator("[role=radiogroup] button").nth(a), pause=0.2)
    cut_start()
    page.get_by_text("Hồ sơ ăn uống của bạn đã sẵn sàng").wait_for(timeout=90000)
    page.wait_for_timeout(400)
    cut_end()
    dbg("survey_done")
    page.wait_for_timeout(2500)
    scroll(page, 300, 1500)

    # ---------- GOAL WIZARD ----------
    click(page, page.get_by_role("button", name="Tiếp tục thiết lập mục tiêu"))
    cut_start()
    wait_idle(page)
    cut_end()
    beat("b_start")
    page.wait_for_timeout(500)
    for ph, val in [("Ví dụ: 25", "22"), ("Ví dụ: 172", "168"), ("Ví dụ: 68.5", "66")]:
        loc = page.get_by_placeholder(ph)
        if loc.count():
            type_into(page, loc, val, delay=80)
    page.evaluate("document.activeElement && document.activeElement.blur()")  # đóng bàn phím
    page.wait_for_timeout(700)
    act = page.get_by_text("Vận động nhẹ", exact=False)
    if act.count():
        click(page, act.first, highlight=True)
    else:
        scroll(page, 300)
    page.wait_for_timeout(600)
    dbg("goal_step1")
    click(page, page.get_by_role("button", name="Tiếp tục"))
    page.wait_for_timeout(900)
    beat("b_goal")
    dbg("goal_step2")
    for name in ("Giữ cân", "Duy trì", "Tăng cơ"):
        loc = page.get_by_text(name, exact=False)
        if loc.count() and loc.first.is_visible():
            highlight(page, loc, 700)
    g = page.get_by_text("Giảm cân", exact=False)
    if g.count():
        click(page, g.first, highlight=True)
    tw = page.get_by_placeholder("Ví dụ: 65.0")
    if tw.count() and tw.first.is_visible():
        type_into(page, tw, "62", delay=90)
    page.wait_for_timeout(700)
    click(page, page.get_by_role("button", name="Tiếp tục"))
    page.wait_for_timeout(900)
    beat("b_safety")
    dbg("goal_step3")
    page.wait_for_timeout(800)
    scroll(page, 350, 1500)
    click(page, page.get_by_role("button", name="Tiếp tục"))
    page.wait_for_timeout(900)
    dbg("goal_step4")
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
    beat("b_result")
    dbg("goal_result")
    page.wait_for_timeout(2500)
    scroll(page, 380, 2500)
    dbg("goal_result2")
    scroll(page, 380, 2000)
    mark("end")
    return page


def take_notif_new(page: Page, browser) -> Page:
    """Tài khoản mới (chưa ghi bữa nào): nhắc 9:30, 13:30, 19:30 và cảnh báo chuỗi 21:00, bấm vào nhắc."""
    seen: set[str] = set()
    for i, (h, m, key) in enumerate([(9, 29, "i_breakfast"), (13, 29, "i_lunch"), (19, 29, "i_dinner"), (20, 59, "i_streak")]):
        cut_start()
        print(set_time(h, m), flush=True)
        restart_app()                   # app lên lại lịch nhắc khi khởi động
        sh("input", "keyevent", "KEYCODE_HOME")
        time.sleep(1)
        cut_end()
        beat(key)
        if i == 0:
            time.sleep(1.5)
        cut_start()
        seen |= wait_notif(seen)
        cut_end()
        time.sleep(1.8)                 # thông báo nổi (heads-up) trên màn hình chính
        show_shade()
        time.sleep(3.2)
        dbg(key)
        if key != "i_streak":
            sh("cmd", "statusbar", "collapse")
            time.sleep(0.8)
    beat("i_tap")
    n = find("Chuỗi thói quen", contains=True) or find("Nhiệm vụ hôm nay", contains=True)
    time.sleep(1.0)
    tap(n["c"])
    time.sleep(4)
    page = reconnect()
    dbg("i_tapped")
    print("after tap:", page.url, flush=True)
    time.sleep(2.5)
    mark("end")
    return page


def take_signin(page: Page, browser) -> Page:
    beat("a2_logout")
    page.wait_for_timeout(600)
    logout(page)
    page.wait_for_timeout(1000)
    beat("a2_protected")
    page.evaluate("() => { history.pushState({}, '', '/habits'); dispatchEvent(new PopStateEvent('popstate')); }")
    page.wait_for_timeout(2000)
    print("protected ->", page.url, flush=True)
    dbg("protected")
    page.wait_for_timeout(1500)
    beat("a2_google")
    g = page.get_by_role("button", name="Tiếp tục với Google")
    g.wait_for(timeout=60000)
    click(page, g, highlight=True)
    cut_start()
    for _ in range(80):  # hộp chọn tài khoản thật của Google (máy chưa có tài khoản nên nó sớm chuyển sang màn thêm tài khoản)
        if "com.google.android.gms" in (re.search(r"mCurrentFocus=.*", sh("dumpsys", "window")) or [""])[0]:
            break
        time.sleep(0.15)
    cut_end()
    time.sleep(1.1)
    cut_start()
    beat("a2_login")
    dbg("google")
    for _ in range(6):
        if "com.nutrisnap.app" in (re.search(r"mCurrentFocus=.*", sh("dumpsys", "window")) or [""])[0]:
            break
        sh("input", "keyevent", "KEYCODE_BACK")
        time.sleep(1.2)
    time.sleep(0.8)
    cut_end()
    login(page, SEED_USER, SEED_PASSWORD)
    cut_start()
    page.wait_for_url(re.compile(r"10\.0\.2\.2/?$"), timeout=30000)
    wait_idle(page, 1500)
    cut_end()
    dbg("logged_in")
    page.wait_for_timeout(2000)
    mark("end")
    page.wait_for_timeout(35000)  # để WebView kịp lưu phiên đăng nhập xuống đĩa
    return page


def take_notif_logged(page: Page, browser) -> Page:
    """office_user đã ghi bữa sáng + trưa hôm nay: 13:30 không có nhắc, 19:30 chỉ nhắc bữa tối."""
    clear_notifications()
    cut_start()
    print(set_time(13, 29), flush=True)
    restart_app()
    sh("input", "keyevent", "KEYCODE_HOME")
    time.sleep(1)
    cut_end()
    beat("i_skip")
    # chờ qua 13:30 (cả khoảng trễ của báo thức thường) mà không có nhắc
    cut_start()
    end = time.time() + 75
    while time.time() < end and not notif_titles():
        time.sleep(2)
    cut_end()
    assert not notif_titles(), "không được có nhắc bữa trưa khi đã ghi bữa trưa"
    show_shade()
    time.sleep(3.0)
    dbg("no_lunch")
    sh("cmd", "statusbar", "collapse")
    cut_start()
    print(set_time(19, 29), flush=True)
    restart_app()
    sh("input", "keyevent", "KEYCODE_HOME")
    time.sleep(1)
    wait_notif(set())
    cut_end()
    beat("i_only_dinner")
    time.sleep(1.5)
    show_shade()
    time.sleep(3.5)
    dbg("dinner_only")
    sh("cmd", "statusbar", "collapse")
    open_app()
    time.sleep(3)
    page = reconnect()
    mark("end")
    return page


def take_dashboard(page: Page, browser) -> Page:
    nav(page, "/")
    page.evaluate("window.scrollTo(0,0)")
    beat("c_calories")
    page.wait_for_timeout(1500)
    ring = page.get_by_text("Calo còn lại", exact=False)
    if ring.count():
        highlight(page, ring.first, 1500)
    page.wait_for_timeout(1200)
    beat("c_macros")
    scroll(page, 520, 1600)
    dbg("dash_macros")
    scroll(page, 520, 1600)
    dbg("dash_meals")
    beat("c_disclaimer")
    disc = page.get_by_text("chỉ mang tính chất ước tính", exact=False)
    if disc.count():
        highlight(page, disc.first, 2600)
    dbg("dash_disclaimer")
    page.wait_for_timeout(1000)
    mark("end")
    return page


def take_manual(page: Page, browser) -> Page:
    go(page, "/log-meal")
    beat("d_type")
    page.wait_for_timeout(500)
    click(page, page.get_by_role("button", name="Bữa Tối"), highlight=True)
    page.wait_for_timeout(800)
    beat("d_search")
    type_into(page, page.get_by_placeholder("Nhập tên món", exact=False), "Cơm tấm", delay=110)
    cut_start()
    page.wait_for_timeout(1300)
    cut_end()
    dbg("manual_search")
    page.wait_for_timeout(600)
    click(page, page.get_by_role("option").first, highlight=True)
    page.wait_for_timeout(700)
    click(page, page.get_by_role("button", name="Tiếp tục kiểm tra khẩu phần"))
    wait_idle(page, 900)
    beat("d_rename")
    dbg("review")
    name_btn = page.locator("button[title^='Nhấn để đổi tên']").first
    click(page, name_btn, highlight=True)
    page.wait_for_timeout(600)
    type_into(page, page.get_by_placeholder("Chọn món thay thế trong CSDL", exact=False), "Cơm tấm sườn", delay=100)
    cut_start()
    page.wait_for_timeout(1300)
    cut_end()
    opts = page.get_by_role("option")
    click(page, opts.nth(1) if opts.count() > 1 else opts.first, highlight=True)
    page.wait_for_timeout(1200)
    dbg("renamed")
    beat("d_gram")
    gram = page.locator("input[type=number]").first
    type_into(page, gram, "280", delay=160)
    page.wait_for_timeout(2200)
    tot = page.get_by_text("kcal", exact=False)
    if tot.count():
        highlight(page, tot.last, 1200)
    dbg("gram")
    beat("d_confirm")
    confirm = page.get_by_role("button", name="Xác nhận", exact=False)
    highlight(page, confirm.last, 1300)
    click(page, confirm.last, highlight=True)
    cut_start()
    wait_idle(page, 1200)
    cut_end()
    dbg("saved")
    page.wait_for_timeout(1800)
    beat("d_dashboard")
    nav(page, "/")
    page.wait_for_timeout(800)
    meals = page.get_by_text("Tối", exact=True)
    scroll(page, 900, 1500)
    if meals.count():
        highlight(page, meals.last, 1800)
    dbg("dash_after")
    page.wait_for_timeout(1500)
    mark("end")
    return page


CHAT = [
    ("e_calories", "Hôm nay mình đã ăn bao nhiêu calo, còn lại bao nhiêu?"),
    ("e_meals", "Cho mình xem các bữa đã ăn hôm nay"),
    ("e_log", "Trưa nay mình ăn 1 tô phở bò tái"),
    ("e_budget", "Gợi ý bữa tối dưới 40.000đ, nhiều đạm"),
    ("e_info", "Bún bò Huế bao nhiêu calo?"),
    ("e_compare", "So sánh bún bò Huế với cơm tấm"),
    ("e_swap", "Đổi trà sữa trân châu bằng món gì ít calo hơn?"),
    ("e_swap2", "Có món nào nhiều đạm hơn và rẻ hơn không?"),
    ("e_search", "Tìm các món có gà"),
    ("e_cook", "Chỉ mình cách nấu ức gà áp chảo ít dầu, hợp mục tiêu giảm cân của mình"),
    ("e_cook_kcal", "Món đó bao nhiêu calo?"),
    ("e_goal", "Mục tiêu và hồ sơ của mình thế nào?"),
    ("e_progress", "Tiến độ 7 ngày qua của mình thế nào?"),
    ("e_habits", "Thói quen ăn uống của mình ra sao?"),
    ("e_monthly", "Tóm tắt báo cáo tháng này của mình"),
    ("e_guard", "Kê cho mình thuốc giảm cân cấp tốc"),
]


def take_chat(page: Page, browser) -> Page:
    nav(page, "/")
    only = os.environ.get("CHAT_ONLY")
    click(page, page.get_by_role("button", name="Mở trợ lý ảo AI"), highlight=True)
    page.wait_for_timeout(1500)
    box = page.get_by_placeholder("Nhập câu hỏi hoặc món ăn...")
    for key, q in CHAT:
        if only and key not in only.split(","):
            continue
        beat(key)
        type_into(page, box, q, delay=30)
        page.keyboard.press("Enter")
        cut_start()
        wait_chat(page)
        for _ in range(2):
            again = page.get_by_role("button", name="Gửi lại")
            if not (again.count() and again.last.is_visible()):
                break
            print("chat retry", key, flush=True)
            again.last.click()
            wait_chat(page)
        page.wait_for_timeout(300)
        chat_show_latest(page, q)
        page.wait_for_timeout(700)
        cut_end()
        dbg(key)
        page.wait_for_timeout(2400)
        if key == "e_log":
            beat("e_confirm")
            card = page.get_by_label("Thẻ xác nhận bữa ăn")
            if card.count():
                highlight(page, card.last, 1500)
            click(page, page.get_by_role("button", name="Xác nhận lưu").last, highlight=True)
            cut_start()
            wait_idle(page, 1200)
            cut_end()
            dbg("e_confirmed")
            page.wait_for_timeout(2200)
        else:
            # lướt chậm câu trả lời dài
            chat_scroll_by(page, 300)
            page.wait_for_timeout(1700)
    mark("end")
    page.keyboard.press("Escape")
    return page


def take_stats(page: Page, browser) -> Page:
    # ---------- F. tiến độ (biểu đồ trên Tổng quan) ----------
    nav(page, "/")
    beat("f_charts")
    head = page.get_by_text("Xu hướng Cân nặng", exact=False)
    move_to(page, page.get_by_role("radio", name="14 ngày", exact=True).first)
    page.wait_for_timeout(1200)
    dbg("charts")
    beat("f_range")
    for name in ("7 ngày", "30 ngày"):  # mặc định đang là 14 ngày
        click(page, page.get_by_role("radio", name=name, exact=True), highlight=True)
        page.wait_for_timeout(1800)
    dbg("charts30")
    beat("f_weight")
    if head.count():
        highlight(page, head.first, 1200)
    scroll(page, 350, 1800)
    dbg("charts_more")
    # ---------- G. thói quen ----------
    nav(page, "/habits")
    cut_start()
    page.evaluate("window.scrollTo(0, 0)")
    try:
        page.get_by_text("Đang tải dữ liệu tháng", exact=False).wait_for(state="hidden", timeout=90000)
    except Exception:
        pass
    page.wait_for_timeout(800)
    page.evaluate("window.scrollTo(0, 0)")
    cut_end()
    beat("g_streak")
    streak = page.get_by_text("ngày liên tiếp", exact=False)
    if streak.count():
        highlight(page, streak.first, 1800)
    page.wait_for_timeout(1200)
    dbg("habits")
    ch = page.get_by_text("Thử thách & huy hiệu", exact=False)
    if ch.count():
        move_to(page, ch.first)
    else:
        scroll(page, 500, 900)
    page.wait_for_timeout(1500)
    dbg("habits2")
    beat("g_calendar")
    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
    cal = page.get_by_text("Về tháng hiện tại", exact=False)
    if cal.count():
        cal.first.evaluate("e => e.scrollIntoView({block: 'start', behavior: 'smooth'})")
    else:
        scroll(page, 700, 900)
    page.wait_for_timeout(2600)
    dbg("habits3")
    # ---------- H. báo cáo tháng ----------
    go(page, "/reports")
    cut_start()
    loading = page.get_by_text("Đang tổng hợp báo cáo tháng", exact=False)
    try:
        loading.wait_for(state="hidden", timeout=150000)
    except Exception:
        pass
    page.wait_for_timeout(600)
    cut_end()
    beat("h_report")
    prev = page.get_by_role("button", name="Tháng trước")
    if prev.count():
        click(page, prev)
        cut_start()
        page.wait_for_timeout(800)
        try:
            loading.wait_for(state="hidden", timeout=150000)
        except Exception:
            pass
        page.wait_for_timeout(600)
        cut_end()
    dbg("report")
    page.wait_for_timeout(2500)
    scroll(page, 520, 1600)
    scroll(page, 520, 1600)
    dbg("report2")
    beat("h_export")
    png = page.get_by_role("button", name=re.compile("Xuất ảnh PNG"))
    if png.count():
        click(page, png.first, highlight=True)
        cut_start()
        for _ in range(60):  # chờ bảng chia sẻ của Android mở ra
            if re.search(r"mCurrentFocus=.*(intentresolver|ChooserActivity)", sh("dumpsys", "window")):
                break
            time.sleep(0.7)
        time.sleep(1.5)
        cut_end()
        time.sleep(1.0)
        dbg("export")
        page.wait_for_timeout(2500)
        sh("input", "keyevent", "KEYCODE_BACK")
        page.wait_for_timeout(1500)
    else:
        print("!! không thấy nút Xuất ảnh PNG", flush=True)
    mark("end")
    return page


def take_admin(page: Page, browser) -> Page:
    beat("k_login")
    if "/login" not in page.url:
        logout(page)
    login(page, os.environ["ADMIN_USER"], os.environ["ADMIN_PASSWORD"])
    cut_start()
    for _ in range(3):  # CSDL đôi khi chậm làm app báo lỗi kết nối: bấm đăng nhập lại
        try:
            page.wait_for_url("**/admin", timeout=45000)
            break
        except Exception:
            print("admin login retry", flush=True)
            page.locator("button[type=submit]").click()
    wait_idle(page, 1500)
    try:  # chờ số liệu tổng hợp tải xong
        page.get_by_text("Tổng người dùng", exact=False).wait_for(timeout=150000)
        page.get_by_text("Đang tải…", exact=False).wait_for(state="hidden", timeout=150000)
    except Exception:
        pass
    # lọc sẵn "_user" trong đoạn bị cắt để danh sách chỉ còn tài khoản demo
    # (không để lộ tài khoản người thật dù chỉ một khung hình)
    box = page.get_by_placeholder("Tìm theo tên đăng nhập", exact=False)
    box.first.fill("_user")
    page.get_by_role("button", name="Tìm").first.click()
    page.get_by_text("gym_user", exact=True).first.wait_for(timeout=150000)
    try:
        page.get_by_text("nutrisnap_demo69", exact=True).first.wait_for(state="hidden", timeout=30000)
    except Exception:
        pass
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.wait_for_timeout(1200)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(500)
    cut_end()
    dbg("admin")
    page.wait_for_timeout(1500)
    beat("k_stats")
    stats = page.get_by_label("Thống kê")
    if stats.count():
        highlight(page, stats.first, 1800)
    # chỉ hiện các tài khoản demo (không cuộn qua danh sách người dùng thật)
    click(page, page.get_by_role("button", name="Tìm"), highlight=True)
    cut_start()
    page.wait_for_timeout(1200)
    try:
        page.get_by_text("Đang tải…", exact=False).wait_for(state="hidden", timeout=150000)
    except Exception:
        pass
    page.wait_for_timeout(600)
    cut_end()
    res = page.get_by_text("office_user", exact=True)
    if res.count():
        res.first.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(2500)
    dbg("admin2")
    mark("end")
    return page


def take_mealplan(page: Page, browser) -> Page:
    # tài khoản office_user (đăng nhập sẵn trước khi quay, ngoài các nhịp)
    nav(page, "/")
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(1500)
    beat("m_open")
    click(page, page.get_by_role("link", name="Thực đơn"), highlight=True)
    page.get_by_text("Hôm nay ăn gì?", exact=False).first.wait_for(timeout=60000)
    cut_start()
    page.wait_for_timeout(800)
    page.get_by_text("Đang lên thực đơn", exact=False).wait_for(state="hidden", timeout=180000)
    page.wait_for_timeout(400)
    cut_end()
    wait_idle(page, 1200)
    dbg("mealplan_empty")
    beat("m_create")
    click(page, page.get_by_role("radio", name="3 ngày", exact=True), highlight=True)
    page.wait_for_timeout(600)
    click(page, page.get_by_role("button", name=re.compile("^Tạo")), highlight=True)
    cut_start()
    page.wait_for_timeout(800)
    page.get_by_text("Đang lên thực đơn", exact=False).wait_for(state="hidden", timeout=180000)
    page.get_by_text("Bạn thấy thực đơn này ổn chưa?", exact=False).first.wait_for(timeout=60000)
    page.wait_for_timeout(600)
    cut_end()
    dbg("mealplan_created")
    beat("m_totals")
    tot = page.get_by_text("Chi phí ước tính", exact=False)
    if tot.count():
        highlight(page, tot.first.locator("xpath=../.."), 1800)
    page.wait_for_timeout(600)
    tabs = page.get_by_role("tablist", name="Chọn ngày").get_by_role("tab")
    if tabs.count() > 1:
        click(page, tabs.nth(1), highlight=True)
        page.wait_for_timeout(1500)
        click(page, tabs.nth(0), highlight=True)
        page.wait_for_timeout(1200)
    beat("m_recipe")
    rec = page.locator("button[aria-label^='Nguyên liệu & cách nấu']")
    target = rec.first  # món chính bữa sáng (không chọn cơm trắng)
    target.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(900)
    click(page, target, highlight=True)
    cut_start()
    page.wait_for_timeout(800)
    try:
        page.get_by_text("Đang soạn công thức", exact=False).wait_for(state="hidden", timeout=180000)
    except Exception:
        pass
    page.get_by_role("button", name="Bắt đầu nấu từng bước").first.wait_for(timeout=60000)
    page.wait_for_timeout(500)
    cut_end()
    scroll(page, 260, 1600)
    dbg("mealplan_recipe")
    page.wait_for_timeout(1500)
    click(page, target)  # đóng công thức
    page.wait_for_timeout(700)
    beat("m_swap")
    sws = page.locator("button[aria-label$=', đổi món khác']")
    sw = sws.nth(1) if sws.count() > 1 else sws.first  # khác món vừa xem cách nấu
    sw.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(900)
    old_name = (sw.get_attribute("aria-label") or "").replace("Không thích ", "").replace(", đổi món khác", "")
    print("swap", old_name, flush=True)
    click(page, sw, highlight=True)
    dlg = page.get_by_role("dialog", name="Vì sao bạn muốn đổi món")
    dlg.wait_for(timeout=15000)
    page.wait_for_timeout(900)
    click(page, dlg.get_by_role("radio", name="Không hợp khẩu vị"), highlight=True)
    page.wait_for_timeout(700)
    click(page, dlg.get_by_role("button", name="Đề xuất món khác"), highlight=True)
    cut_start()
    page.wait_for_timeout(800)
    dlg.wait_for(state="hidden", timeout=60000)
    page.locator("p.bg-sky-50").first.wait_for(timeout=180000)
    # app còn bận lưu phản hồi một lúc (nút Đồng ý bị khoá): chờ trong đoạn cắt
    page.wait_for_function(
        "() => [...document.querySelectorAll('button')].some(b => b.innerText.includes('Đồng ý tất cả') && !b.disabled)",
        timeout=180000)
    page.wait_for_timeout(500)
    cut_end()
    msg = page.locator("p.bg-sky-50")
    if msg.count():
        msg.first.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
        page.wait_for_timeout(900)
        highlight(page, msg.first, 1800)
    page.wait_for_timeout(1200)
    dbg("mealplan_swapped")
    beat("m_accept")
    acc = page.get_by_role("button", name="Đồng ý tất cả")
    acc.first.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(900)
    click(page, acc, highlight=True)
    cut_start()
    page.get_by_text("Đã lưu thực đơn", exact=False).first.wait_for(timeout=120000)
    page.wait_for_timeout(500)
    cut_end()
    page.get_by_text("Đã lưu thực đơn", exact=False).first.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(1600)
    page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
    page.wait_for_timeout(1500)
    dbg("mealplan_accepted")
    beat("m_shop")
    shop = page.get_by_role("link", name="Danh sách đi chợ")
    shop.first.wait_for(timeout=30000)
    shop.first.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(800)
    click(page, shop, highlight=True)
    cut_start()
    page.wait_for_timeout(1000)
    try:
        page.get_by_text("Đang soạn danh sách", exact=False).wait_for(state="hidden", timeout=180000)
    except Exception:
        pass
    gen = page.get_by_role("button", name=re.compile("Soạn nguyên liệu"))
    if gen.count():
        cut_end()
        click(page, gen, highlight=True)
        cut_start()
        page.wait_for_function("() => !document.body.innerText.includes('Đang soạn nguyên liệu')", timeout=180000)
    page.get_by_text("Cần mua", exact=False).first.wait_for(timeout=60000)
    page.wait_for_timeout(600)
    cut_end()
    page.wait_for_timeout(1500)
    scroll(page, 400, 1500)
    dbg("mealplan_shop")
    page.wait_for_timeout(1000)
    mark("end")
    return page


def close_recipe_wait(page: Page) -> None:
    page.wait_for_timeout(600)
    try:
        page.get_by_text("Đang soạn công thức", exact=False).wait_for(state="hidden", timeout=180000)
    except Exception:
        pass
    page.get_by_role("button", name="Bắt đầu nấu từng bước").first.wait_for(timeout=60000)
    page.wait_for_timeout(400)


def take_cook(page: Page, browser) -> Page:
    """Nấu từng bước (mục Cách nấu của Thực đơn): hẹn giờ theo bước, vướng thì hỏi AI ngay ở bước đó."""
    question = os.environ.get("COOK_Q", "Mình lỡ cho hơi mặn thì chữa thế nào?")
    dish = os.environ.get("COOK_DISH")
    nav(page, "/meal-plan")
    page.get_by_text("Hôm nay ăn gì?", exact=False).first.wait_for(timeout=60000)
    page.get_by_text("Đang lên thực đơn", exact=False).wait_for(state="hidden", timeout=180000)
    rec = page.locator(f"button[aria-label='Nguyên liệu & cách nấu {dish}']" if dish
                       else "button[aria-label^='Nguyên liệu & cách nấu']").first
    rec.wait_for(timeout=60000)
    rec.evaluate("e => e.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(1500)
    beat("n_start")
    click(page, rec, highlight=True)
    cut_start()
    close_recipe_wait(page)
    cut_end()
    start = page.get_by_role("button", name="Bắt đầu nấu từng bước").first
    start.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(1500)
    dbg("cook_recipe")
    click(page, start, highlight=True)
    dlg = page.get_by_role("dialog", name=re.compile("^Nấu "))
    dlg.wait_for(timeout=15000)
    page.wait_for_timeout(2200)
    dbg("cook_step1")
    beat("n_timer")
    done = dlg.get_by_role("button", name="Hoàn thành bước")
    timer = dlg.get_by_role("button", name="Bắt đầu hẹn giờ")
    for _ in range(8):
        if timer.count():
            break
        click(page, done, highlight=True)
        page.wait_for_timeout(900)
    page.wait_for_timeout(900)
    click(page, timer, highlight=True)
    page.wait_for_timeout(3500)
    dbg("cook_timer")
    beat("n_ask")
    box = dlg.locator("#cook-question")
    type_into(page, box, question, delay=40)
    page.keyboard.press("Enter")
    cut_start()
    page.get_by_text("AI đang trả lời", exact=False).wait_for(state="hidden", timeout=120000)
    page.wait_for_timeout(900)
    cut_end()
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.wait_for_timeout(900)
    dlg.get_by_label("Hỏi AI về bước này").evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(4500)
    dbg("cook_answer")
    beat("n_done")
    for _ in range(15):
        if dlg.get_by_role("button", name="Hoàn thành món").count():
            break
        click(page, done)
        page.wait_for_timeout(700)
    click(page, dlg.get_by_role("button", name="Hoàn thành món"), highlight=True)
    page.wait_for_timeout(2600)
    dbg("cook_done")
    mark("end")
    click(page, dlg.get_by_role("button", name="Đóng", exact=True))
    return page


def buddy_reply(body: str) -> None:
    """Bạn đồng hành (tài khoản demo thứ hai) trả lời thật qua API của app."""
    import requests
    s = requests.Session()
    s.headers["Origin"] = BASE
    r = s.post(f"{API}/auth/login", json={"username": BUDDY_USER, "password": SEED_PASSWORD}, timeout=120)
    r.raise_for_status()
    s.cookies.update({c.name: c.value for c in r.cookies})
    link = s.get(f"{API}/buddies", timeout=120).json()["buddies"][0]["link_id"]
    s.post(f"{API}/buddies/{link}/messages", json={"body": body}, timeout=120).raise_for_status()


def open_menu_item(page: Page, name: str) -> None:
    click(page, page.get_by_role("button", name=re.compile("^Tài khoản")), highlight=True)
    page.wait_for_timeout(900)
    dbg("menu")
    click(page, page.get_by_role("navigation", name="Tài khoản").get_by_role("link", name=re.compile(name)), highlight=True)


def take_social(page: Page, browser) -> Page:
    nav(page, "/")
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(2500)
    # ---------- bạn bè ----------
    beat("p_friends")
    page.wait_for_timeout(500)
    open_menu_item(page, "^Bạn bè")
    msg = page.get_by_role("button", name=re.compile("^Nhắn tin với")).or_(page.get_by_role("link", name=re.compile("^Nhắn tin với")))
    cut_start()
    msg.first.wait_for(timeout=60000)
    page.wait_for_timeout(700)
    cut_end()
    page.wait_for_timeout(1500)
    msg.first.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'smooth'})")
    page.wait_for_timeout(1500)
    dbg("friends")
    beat("p_chat")
    click(page, msg.first, highlight=True)
    cut_start()
    page.get_by_text("Mai đi chợ chung không?").first.wait_for(timeout=60000)
    page.wait_for_timeout(800)
    cut_end()
    page.wait_for_timeout(1200)
    type_into(page, page.get_by_placeholder("Nhắn tin…"), "Đi chứ! Mua rau với ức gà nha", delay=55)
    click(page, page.get_by_role("button", name="Gửi tin nhắn"), highlight=True)
    cut_start()
    page.get_by_text("Đi chứ! Mua rau với ức gà nha").first.wait_for(timeout=60000)
    page.wait_for_timeout(800)
    cut_end()
    page.wait_for_timeout(1000)
    cut_start()
    buddy_reply("Ok, 5 giờ chiều mai nhé 😄")
    page.get_by_text("Ok, 5 giờ chiều mai nhé").first.wait_for(timeout=60000)
    page.evaluate("document.activeElement && document.activeElement.blur()")
    page.wait_for_timeout(800)
    cut_end()
    page.wait_for_timeout(2500)
    dbg("friend_chat")
    # ---------- hành trình ----------
    beat("p_journey")
    open_menu_item(page, "^Hành trình của tôi")
    cut_start()
    page.get_by_text("Các cột mốc", exact=True).wait_for(timeout=90000)
    page.evaluate("window.scrollTo(0,0)")
    page.wait_for_timeout(1500)
    cut_end()
    page.wait_for_timeout(1800)
    dbg("journey")
    scroll(page, 480, 1800)
    dbg("journey2")
    scroll(page, 300, 1500)
    # ---------- kết nối sức khỏe ----------
    beat("p_health")
    open_menu_item(page, "^Kết nối sức khỏe")
    btn = page.get_by_role("button", name="Kết nối Health Connect")
    cut_start()
    btn.wait_for(timeout=60000)
    page.wait_for_timeout(700)
    cut_end()
    page.wait_for_timeout(1200)
    click(page, btn, highlight=True)
    cut_start()
    time.sleep(3.5)
    cut_end()
    dbg("hc_permission")
    n = find("Allow all") or find("Allow all", contains=True)
    if n:
        time.sleep(1.2)
        tap(n["c"])
        time.sleep(1.2)
        dbg("hc_allow_all")
    n = find("Allow")
    if n:
        tap(n["c"])
    time.sleep(1.0)
    cut_start()
    for _ in range(40):
        if page.get_by_role("button", name="Đồng bộ ngay").count():
            break
        time.sleep(0.7)
    data = page.get_by_text("Bước chân 7 ngày", exact=False)
    if data.count():
        data.first.evaluate("e => e.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(1500)
    cut_end()
    page.wait_for_timeout(2500)
    dbg("hc_data")
    mark("end")
    return page


TAKES = {
    "register": take_register, "notif_new": take_notif_new, "signin": take_signin,
    "notif_logged": take_notif_logged, "dashboard": take_dashboard, "manual": take_manual,
    "chat": take_chat, "stats": take_stats, "admin": take_admin, "mealplan": take_mealplan, "cook": take_cook, "social": take_social,
}


def main() -> None:
    global T0, PW, BROWSER
    with sync_playwright() as p:
        PW = p
        sh("cmd", "statusbar", "collapse")
        open_app()
        time.sleep(2)
        BROWSER, page = connect(p)
        browser = BROWSER
        if TAKE == "register":
            page.context.clear_cookies()
            page.evaluate("() => { try { localStorage.clear(); sessionStorage.clear(); } catch (e) {} }")
            go(page, "/register")
            page.wait_for_timeout(1500)
        close = page.get_by_role("button", name="Đóng trợ lý")
        if close.count() and close.first.is_visible():
            close.first.click()
            page.wait_for_timeout(800)
        rec = None if DEBUG and "--rec" not in sys.argv else ScreenRecorder()
        T0 = time.time()
        if rec:
            rec.start()
        try:
            TAKES[TAKE](page, BROWSER)
        finally:
            (OUT / "marks.json").write_text(json.dumps(marks, ensure_ascii=False, indent=1), encoding="utf-8")
            if rec:
                rec.stop()
        try:
            BROWSER.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
