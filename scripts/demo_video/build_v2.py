"""Dựng video demo NutriSnap bản 2 (không lồng tiếng, phụ đề tiếng Anh) từ các take của record_v2.py.

Chạy: python scripts/demo_video/build_v2.py <takes_root> <out_dir>
Kết quả trong <out_dir>: video_clean.mp4, video_subtitled.mp4, subtitles_en.srt, script.txt, timeline.json
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from scenes_v2 import INTRO, OUTRO, SECTIONS  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = ROOT / "src/frontend/public/fonts"
LAUNCH_IMG = ROOT / "src/frontend/public/branding/nutrisnap-launch.png"
W, H, FPS = 1080, 1920, 30
# khung điện thoại: màn hình 1080x2340 thu về 720x1560
SX, SY, SW, SH = 180, 60, 720, 1560
BEZEL = 16
LINE_SLOT = 4.5          # mỗi dòng phụ đề: hiện 4,0 s + nghỉ 0,5 s
LINE_GAP = 0.5
LEAD = 0.25              # phụ đề bắt đầu sau đầu nhịp
KEEP_IN_CUT = 0.4        # giữ lại tối đa 0,4 s của mỗi đoạn chờ
MAX_SPEED = 4.0
TITLE_LEN = 1.0
CARD_LEN = 4.5

TAKES = Path(sys.argv[1])
OUT = Path(sys.argv[2])
WORK = OUT / "work_v2"
WORK.mkdir(parents=True, exist_ok=True)

BG_TOP, BG_BOT = (236, 248, 241), (214, 236, 224)
INK = (16, 51, 31)


def font(weight: int, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"Inter-{weight}.ttf"), size)


def run(args: list[str], cwd: Path | None = None) -> None:
    r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:])
        raise SystemExit(f"ffmpeg failed: {' '.join(map(str, args[:14]))}")


# ---------------------------------------------------------------- đồ hoạ
def background() -> Image.Image:
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOT)))
    return im


def phone_layers() -> tuple[Path, Path]:
    """bg.png: nền + thân máy (đặt dưới video); frame.png: viền máy có lỗ màn hình bo góc (đặt trên video)."""
    bg = background()
    x0, y0, x1, y1 = SX - BEZEL, SY - BEZEL, SX + SW + BEZEL, SY + SH + BEZEL
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0 + 6, y0 + 18, x1 + 6, y1 + 18), 74, fill=(20, 60, 40, 90))
    bg = Image.alpha_composite(bg.convert("RGBA"), sh.filter(ImageFilter.GaussianBlur(22)))
    ImageDraw.Draw(bg).rounded_rectangle((x0, y0, x1, y1), 74, fill=(18, 22, 20, 255))
    bg.convert("RGB").save(WORK / "bg.png")
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(frame)
    d.rounded_rectangle((x0, y0, x1, y1), 74, fill=(18, 22, 20, 255))
    d.rounded_rectangle((x0 + 3, y0 + 3, x1 - 3, y1 - 3), 71, outline=(70, 78, 74, 255), width=2)
    hole = Image.new("L", (W, H), 0)
    ImageDraw.Draw(hole).rounded_rectangle((SX, SY, SX + SW, SY + SH), 56, fill=255)
    frame.putalpha(ImageChops.darker(frame.getchannel("A"), ImageChops.invert(hole)))
    frame.save(WORK / "frame.png")
    return WORK / "bg.png", WORK / "frame.png"


def title_card(i: int, title: str) -> Path:
    p = WORK / f"title_{i:02d}.png"
    im = background()
    d = ImageDraw.Draw(im)
    logo = Image.open(LAUNCH_IMG).convert("RGB")
    lw = 220
    logo = logo.crop((0, int(logo.height * 0.17), logo.width, int(logo.height * 0.83)))
    logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    m = Image.new("L", logo.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, *logo.size), 36, fill=255)
    im.paste(logo, ((W - lw) // 2, 640), m)
    d.text((W // 2, 640 + logo.height + 70), title, font=font(700, 86), fill=INK, anchor="mt")
    d.rounded_rectangle((W // 2 - 60, 640 + logo.height + 200, W // 2 + 60, 640 + logo.height + 208), 4, fill=(22, 163, 74))
    im.save(p)
    return p


def poster_card(kind: str) -> Path:
    p = WORK / f"card_{kind}.png"
    im = background()
    poster = Image.open(LAUNCH_IMG).convert("RGB")
    ph = 1320 if kind == "intro" else 1080
    poster = poster.resize((int(poster.width * ph / poster.height), ph), Image.LANCZOS)
    m = Image.new("L", poster.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, *poster.size), 48, fill=255)
    top = 150 if kind == "intro" else 120
    im.paste(poster, ((W - poster.width) // 2, top), m)
    if kind == "outro":
        d = ImageDraw.Draw(im)
        d.text((W // 2, top + ph + 80), "Snap. Track. Stay healthy.", font=font(700, 72), fill=INK, anchor="mt")
    im.save(p)
    return p


# ---------------------------------------------------------------- mốc
def load_marks(take: str) -> list[tuple[str, float]]:
    return [tuple(m) for m in json.loads((TAKES / take / "marks.json").read_text(encoding="utf-8"))]


def beat_intervals(marks, bid: str) -> list[tuple[float, float]]:
    names = [n for n, _ in marks]
    i = names.index(f"b:{bid}")
    s = marks[i][1]
    e = next(t for n, t in marks[i + 1:] if n.startswith("b:") or n == "end")
    cuts, open_t = [], None
    for n, t in marks:
        if n == "cut_start":
            open_t = t
        elif n == "cut_end" and open_t is not None:
            if t - open_t > KEEP_IN_CUT:
                cuts.append((open_t + KEEP_IN_CUT / 2, t - KEEP_IN_CUT / 2))
            open_t = None
    out, cur = [], s
    for a, b in cuts:
        if b <= s or a >= e:
            continue
        a, b = max(a, s), min(b, e)
        if a > cur:
            out.append((cur, a))
        cur = max(cur, b)
    if e > cur:
        out.append((cur, e))
    return [(a, b) for a, b in out if b - a > 0.05]


_freezes: dict[str, list[tuple[float, float]]] = {}


def freezes(take: str) -> list[tuple[float, float]]:
    """Các đoạn hình đứng yên (máy ảo khựng, chờ) trong footage của take."""
    if take not in _freezes:
        cache = TAKES / take / "freezes.json"
        if not cache.exists():
            r = subprocess.run([FF, "-hide_banner", "-i", str(TAKES / take / "raw.mp4"), "-vf",
                                "fps=15,freezedetect=n=0.0002:d=0.6", "-an", "-f", "null", "-"], capture_output=True, text=True)
            st = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", r.stderr)]
            en = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", r.stderr)]
            cache.write_text(json.dumps(list(zip(st, en + [1e9]))), encoding="utf-8")
        _freezes[take] = [tuple(x) for x in json.loads(cache.read_text(encoding="utf-8"))]
    return _freezes[take]


def drop_freezes(iv: list[tuple[float, float]], take: str, target: float) -> list[tuple[float, float]]:
    """Footage dài hơn nhiều so với lời: rút mỗi đoạn đứng yên còn `keep` giây, chỉ rút vừa đủ."""
    best = iv
    for keep in (3.0, 2.0, 1.5, 1.0, 0.7, 0.5, 0.35):
        if sum(b - a for a, b in best) <= target * 2.2:
            break
        cuts = [(a + keep / 2, b - keep / 2) for a, b in freezes(take) if b - a > keep]
        best = []
        for a, b in iv:
            cur = a
            for c, d in cuts:
                if d <= cur or c >= b:
                    continue
                if c > cur:
                    best.append((cur, c))
                cur = max(cur, d)
            if b > cur:
                best.append((cur, b))
        best = [(a, b) for a, b in best if b - a > 0.05]
    return best


def trim_middle(iv: list[tuple[float, float]], keep: float) -> list[tuple[float, float]]:
    """Giữ `keep` giây: nửa đầu và nửa cuối của footage, bỏ phần giữa."""
    half = keep / 2
    head, acc = [], 0.0
    for a, b in iv:
        if acc + (b - a) >= half:
            head.append((a, a + half - acc))
            break
        head.append((a, b))
        acc += b - a
    tail, acc = [], 0.0
    for a, b in reversed(iv):
        if acc + (b - a) >= half:
            tail.insert(0, (b - (half - acc), b))
            break
        tail.insert(0, (a, b))
        acc += b - a
    return head + tail


# ---------------------------------------------------------------- phụ đề
def ts(t: float, sep: str = ",") -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def ass_ts(t: float) -> str:
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def check_line(line: str) -> None:
    n = len(line.replace("–", " ").split())
    assert n <= 12, f"dòng phụ đề quá 12 từ ({n}): {line}"


def clip_from_image(img: Path, length: float, out: Path, fade: float = 0.25) -> None:
    run(["-loop", "1", "-framerate", str(FPS), "-t", f"{length:.3f}", "-i", str(img),
         "-vf", f"fade=t=in:d={fade},fade=t=out:st={length - fade:.3f}:d={fade},format=yuv420p",
         "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-r", str(FPS), str(out)])


def main() -> None:
    bg, frame = phone_layers()
    clips, subs, timeline = [], [], []
    t = 0.0
    k = 0

    def add_lines(lines: list[str], start: float, length: float, scene: str, desc: str) -> None:
        if not lines:
            return
        slot = max(LINE_SLOT, (length - LEAD) / len(lines))
        for j, ln in enumerate(lines):
            check_line(ln)
            a = start + LEAD + j * slot
            b = a + min(slot - LINE_GAP, 6.0)
            subs.append({"a": round(a, 3), "b": round(b, 3), "text": ln, "scene": scene, "desc": desc})

    # ---------- intro ----------
    c = WORK / f"c{k:03d}.mp4"; k += 1
    clip_from_image(poster_card("intro"), CARD_LEN, c, fade=0.5)
    clips.append(c)
    add_lines([INTRO], t, CARD_LEN, "Intro", "Logo NutriSnap.")
    timeline.append({"scene": "Intro", "start": t, "end": t + CARD_LEN})
    t += CARD_LEN

    for si, sec in enumerate(SECTIONS):
        c = WORK / f"c{k:03d}.mp4"; k += 1
        clip_from_image(title_card(si, sec["title"]), TITLE_LEN, c, fade=0.2)
        clips.append(c)
        timeline.append({"scene": f"Title: {sec['title']}", "start": t, "end": t + TITLE_LEN})
        t += TITLE_LEN
        for bt in sec["beats"]:
            take = bt.get("take", sec["take"])
            marks = load_marks(take)
            iv = [x for bid in (bt["id"], *bt.get("also", [])) for x in beat_intervals(marks, bid)]
            target = len(bt["lines"]) * LINE_SLOT if bt["lines"] else bt.get("min", 2.0)
            iv = drop_freezes(iv, take, target)
            foot = sum(b - a for a, b in iv)
            speed = max(1.0, min(MAX_SPEED, foot / target))
            length = max(target, foot / speed)
            if bt.get("max") and length > bt["max"]:
                length = max(target, bt["max"])
                speed = max(1.0, min(MAX_SPEED, foot / length))
                if foot / speed > length + 0.05:
                    iv = trim_middle(iv, length * speed)
                    foot = sum(b - a for a, b in iv)
            # ghép các đoạn giữ lại -> tua -> thu nhỏ vào khung máy
            fp, labels = [], []
            for j, (a, b) in enumerate(iv):
                fp.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[s{j}]")
                labels.append(f"[s{j}]")
            fp.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0[cat]")
            fp.append(f"[cat]setpts=PTS/{speed:.4f},fps={FPS},scale={SW}:{SH}:flags=lanczos,"
                      f"tpad=stop_mode=clone:stop_duration=30,trim=duration={length:.3f},setpts=PTS-STARTPTS[scr]")
            fp.append(f"[1:v][scr]overlay={SX}:{SY}:shortest=1[v1]")
            fp.append("[v1][2:v]overlay=0:0[v2]")
            inputs = ["-i", str(TAKES / take / "raw.mp4"), "-loop", "1", "-i", str(bg), "-loop", "1", "-i", str(frame)]
            last = "v2"
            fp.append(f"[{last}]trim=duration={length:.3f},fade=t=in:d=0.15,fade=t=out:st={length - 0.15:.3f}:d=0.15,format=yuv420p[out]")
            c = WORK / f"c{k:03d}.mp4"; k += 1
            run([*inputs, "-filter_complex", ";".join(fp), "-map", "[out]", "-t", f"{length:.3f}",
                 "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-r", str(FPS), str(c)])
            clips.append(c)
            add_lines(bt["lines"], t, length, sec["title"], bt["desc"])
            timeline.append({"scene": f"{sec['title']} / {bt['id']}", "start": round(t, 2), "end": round(t + length, 2),
                             "footage": round(foot, 2), "speed": round(speed, 2)})
            print(f"{bt['id']:14s} t={t:6.1f} len={length:5.1f} foot={foot:5.1f} speed={speed:.2f}", flush=True)
            t += length

    # ---------- outro ----------
    c = WORK / f"c{k:03d}.mp4"; k += 1
    clip_from_image(poster_card("outro"), CARD_LEN, c, fade=0.5)
    clips.append(c)
    add_lines([OUTRO], t, CARD_LEN, "Outro", "Logo NutriSnap + khẩu hiệu.")
    timeline.append({"scene": "Outro", "start": t, "end": t + CARD_LEN})
    t += CARD_LEN
    total = t

    (WORK / "concat.txt").write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    run(["-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "video.mp4"], cwd=WORK)

    # nhạc nền rất nhỏ, không lời (hợp âm tổng hợp, không dùng nhạc có bản quyền)
    chord = "0.5*(sin(2*PI*{a}*t)+sin(2*PI*{b}*t)+sin(2*PI*{c}*t))"
    prog = [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)]
    expr = "+".join(f"between(mod(t,16),{4 * j},{4 * j + 4})*" + chord.format(a=a, b=b, c=c)
                    for j, (a, b, c) in enumerate(prog))
    run(["-f", "lavfi", "-i", f"aevalsrc='0.025*({expr})*(0.75+0.25*sin(2*PI*0.25*t))':s=48000:d={total:.3f}",
         "-af", f"lowpass=f=1100,aformat=channel_layouts=stereo,afade=t=in:d=2,afade=t=out:st={total - 3:.3f}:d=3",
         "-c:a", "pcm_s16le", str(WORK / "music.wav")])

    # phụ đề .srt + .ass (chữ đậm màu trên nền sáng, nằm dưới khung máy)
    (OUT / "subtitles_en.srt").write_text("".join(
        f"{i + 1}\n{ts(s['a'])} --> {ts(s['b'])}\n{s['text']}\n\n" for i, s in enumerate(subs)), encoding="utf-8")
    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Sub,Inter SemiBold,50,&H001F3310,&H001F3310,&H00F1F8EC,&H00000000,0,0,0,0,100,100,0,0,1,2.5,0,2,70,70,92,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for s in subs:
        ass.append(f"Dialogue: 0,{ass_ts(s['a'])},{ass_ts(s['b'])},Sub,,0,0,0,,{{\\fad(150,150)}}{s['text']}")
    (WORK / "subs.ass").write_text("\n".join(ass) + "\n", encoding="utf-8-sig")
    fonts = WORK / "fonts"
    fonts.mkdir(exist_ok=True)
    for f in FONT_DIR.glob("Inter-*.ttf"):
        (fonts / f.name).write_bytes(f.read_bytes())

    enc = ["-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-profile:v", "high", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest"]
    run(["-i", "video.mp4", "-i", "music.wav", *enc, str((OUT / "video_clean.mp4").resolve())], cwd=WORK)
    run(["-i", "video.mp4", "-i", "music.wav", "-vf", "subtitles=subs.ass:fontsdir=fonts", *enc,
         str((OUT / "video_subtitled.mp4").resolve())], cwd=WORK)

    # kịch bản lồng tiếng
    lines = [
        "NutriSnap – Kịch bản lồng tiếng (tiếng Anh)",
        f"Tổng thời lượng: {int(total // 60)}:{total % 60:04.1f}. Video không có giọng nói; nhạc nền rất nhỏ, không lời.",
        "Định dạng: [bắt đầu --> kết thúc] lời tiếng Anh || mô tả cảnh",
        "",
        "GHI CHÚ QUAY:",
        "- Quay trên app Android thật (APK debug Capacitor) trong emulator Pixel 7 Pro, backend FastAPI + Gemini chạy thật.",
        "- Bản app: nhánh feature/coach-goals (commit e0c7150). Phần AI Assistant dùng lại cảnh quay trước (khung chat không đổi),",
        "  quay trên tài khoản demo office_user.",
        "- Tài khoản: 1 tài khoản mới tạo trong video; tài khoản demo minh_demo và bạn đồng hành lan_demo, dữ liệu mẫu nạp bằng",
        "  script scripts/seed_test_account.py của dự án. Không dùng dữ liệu cá nhân thật. Mật khẩu luôn hiển thị dạng che.",
        "- Đăng nhập Google: quay tới hộp chọn tài khoản THẬT của Google rồi quay lại, KHÔNG hoàn tất đăng nhập",
        "  (máy giả lập không có tài khoản Google). Sau đó đăng nhập bằng mật khẩu.",
        "- Chat bạn bè: tin trả lời của Lan do tài khoản lan_demo gửi thật qua API của app.",
        "- Kết nối sức khỏe: quyền Health Connect cấp thật; máy giả lập không có cảm biến nên lần đồng bộ báo 0 ngày,",
        "  số bước/cân nặng trên biểu đồ là dữ liệu mẫu của tài khoản demo.",
        "- Cảnh Thông báo nhắc nhở: ĐỔI GIỜ HỆ THỐNG của máy giả lập (Cài đặt > Ngày & giờ, tắt giờ tự động)",
        "  sang 9:29, 13:29, 19:29, 20:59 rồi mở lại app để app lên lịch nhắc. KHÔNG sửa code app, không commit thay đổi nào.",
        "- Giờ nhắc thật trong code (src/frontend/src/notifications/mealReminders.ts): 9:30 sáng, 13:30 trưa, 19:30 tối,",
        "  21:00 cảnh báo chuỗi. Lời phụ đề dùng đúng các giờ này.",
        "- Đoạn chờ AI trả lời / tải trang đã được cắt; đoạn thao tác dài được tua nhanh tối đa x4 (không gắn ký hiệu tua).",
        "- Theo yêu cầu, video KHÔNG có: nhận diện món từ ảnh bằng AI, chỉnh bằng giọng nói/văn bản trong màn ghi bữa, ngoại tuyến,",
        "  ghi món thủ công, trang quản trị (admin).",
        "",
    ]
    for s in subs:
        lines.append(f"[{ts(s['a'], '.')} --> {ts(s['b'], '.')}] {s['text']}  ||  {s['scene']}: {s['desc']}")
    (OUT / "script.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "timeline.json").write_text(json.dumps({"total": total, "timeline": timeline, "subs": subs},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"TOTAL {total:.1f}s, {len(subs)} dòng phụ đề")


if __name__ == "__main__":
    main()
