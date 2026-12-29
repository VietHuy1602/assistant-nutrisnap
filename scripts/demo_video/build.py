"""Dựng video demo NutriSnap từ bản quay của record.py.

Chạy: python scripts/demo_video/build.py <take_dir> <out_dir>
  <take_dir> chứa raw.webm + marks.json
  <out_dir>  nhận nutrisnap_demo.mp4, nutrisnap_demo.srt, script.md, timeline.json
"""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
if "--android" in sys.argv:
    from scenes_android import DISCLAIMER, SCENES  # noqa: E402
else:
    from scenes import DISCLAIMER, SCENES  # noqa: E402

FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = ROOT / "src/frontend/public/fonts"
LAUNCH_IMG = ROOT / "src/frontend/public/branding/nutrisnap-launch.png"
VOICE = "vi-VN-HoaiMyNeural"
RATE = "+0%"
ANDROID = "--android" in sys.argv   # bản quay emulator Android: video dọc 1080x1920
W, H, FPS = (1080, 1920, 30) if ANDROID else (1920, 1080, 30)
LEAD, TAIL = 0.5, 0.9        # khoảng lặng trước/sau lời đọc mỗi cảnh
KEEP_IN_CUT = 0.6              # giữ lại tối đa ~0,6 s của mỗi đoạn chờ loading
MAX_SPEED = 2.0

TAKE = Path(sys.argv[1])
OUT = Path(sys.argv[2])
WORK = OUT / "work"
WORK.mkdir(parents=True, exist_ok=True)


def font(weight: int, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / f"Inter-{weight}.ttf"), size)


def run(args: list[str], cwd: Path | None = None) -> None:
    r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:])
        raise SystemExit(f"ffmpeg failed: {' '.join(args[:12])}")


# ---------------------------------------------------------------- TTS
async def tts(text: str, path: Path) -> None:
    for attempt in range(5):
        try:
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(path))
            return
        except Exception as exc:  # noqa: BLE001 - dịch vụ TTS đôi khi đóng kết nối tạm thời
            print("TTS retry", attempt, exc.__class__.__name__)
            await asyncio.sleep(3 + attempt * 3)
    raise RuntimeError("TTS failed")


def wav_dur(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def make_tts(i: int, text: str) -> tuple[Path, float]:
    mp3, wav = WORK / f"tts_{i:02d}.mp3", WORK / f"tts_{i:02d}.wav"
    if not wav.exists():
        asyncio.run(tts(text, mp3))
        run(["-i", str(mp3), "-ar", "48000", "-ac", "2", str(wav)])
    return wav, wav_dur(wav)


# ---------------------------------------------------------------- overlays
def pill(text: str, path: Path, bg=(15, 118, 66, 235), fg=(255, 255, 255), size=34, weight=700) -> None:
    f = font(weight, size)
    tw = f.getbbox(text)[2]
    pad_x, h = 28, size + 30
    im = Image.new("RGBA", (tw + pad_x * 2 + 8, h + 8), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((4, 6, tw + pad_x * 2 + 4, h + 6), h // 2, fill=(0, 0, 0, 70))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(4)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, tw + pad_x * 2, h), h // 2, fill=bg)
    d.text((pad_x, h / 2), text, font=f, fill=fg, anchor="lm")
    im.save(path)


def card_portrait(kind: str, path: Path) -> None:
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(236 - 20 * t), int(250 - 8 * t), int(242 - 14 * t)))
    # thẻ chỉ có ảnh thương hiệu, không chèn chữ (phụ đề nằm ở đáy khung)
    poster = Image.open(LAUNCH_IMG).convert("RGB")
    ph = 1440
    poster = poster.resize((int(poster.width * ph / poster.height), ph), Image.LANCZOS)
    mask = Image.new("L", poster.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *poster.size), 48, fill=255)
    im.paste(poster, ((W - poster.width) // 2, 170), mask)
    im.save(path)


def card(kind: str, path: Path) -> None:
    if ANDROID:
        return card_portrait(kind, path)
    im = Image.new("RGB", (W, H), (246, 250, 247))
    d = ImageDraw.Draw(im)
    for y in range(H):  # nền chuyển màu nhẹ
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(236 - 20 * t), int(250 - 8 * t), int(242 - 14 * t)))
    poster = Image.open(LAUNCH_IMG).convert("RGB")
    ph = 860
    poster = poster.resize((int(poster.width * ph / poster.height), ph))
    mask = Image.new("L", poster.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *poster.size), 48, fill=255)
    im.paste(poster, (170, (H - ph) // 2), mask)
    x = 820
    d.text((x, 300), "NutriSnap", font=font(700, 128), fill=(16, 110, 62))
    if kind == "intro":
        d.text((x, 470), "Trợ lý dinh dưỡng AI giúp ghi bữa ăn", font=font(600, 54), fill=(22, 40, 32))
        d.text((x, 540), "nhanh, chính xác và bền vững.", font=font(600, 54), fill=(22, 40, 32))
        d.text((x, 650), "Video demo sản phẩm · giao diện web · tiếng Việt", font=font(500, 34), fill=(70, 95, 80))
    else:
        lines = ["• Ghi bữa ăn ít tốn công: thực đơn, ảnh, nhập tay, chat",
                 "• Người dùng luôn kiểm tra và xác nhận trước khi lưu",
                 "• Số liệu do backend tính từ CSDL món Việt, ghi rõ là ước tính"]
        for k, ln in enumerate(lines):
            d.text((x, 470 + k * 70), ln, font=font(500, 34), fill=(22, 40, 32))
        d.text((x, 720), "Đồ án CSC10014 – FIT, HCMUS", font=font(700, 46), fill=(16, 110, 62))
    d.text((x, 860), DISCLAIMER, font=font(500, 25), fill=(90, 105, 96))
    im.save(path)


# ---------------------------------------------------------------- marks
def load_marks() -> list[tuple[str, float]]:
    return [tuple(m) for m in json.loads((TAKE / "marks.json").read_text(encoding="utf-8"))]


def keep_intervals(marks, start_name: str, end_name: str) -> list[tuple[float, float]]:
    times = {}
    for n, t in marks:
        times.setdefault(n, t)
    s, e = times[start_name], times[end_name]
    cuts, open_t = [], None
    for n, t in marks:
        if n == "cut_start":
            open_t = t
        elif n == "cut_end" and open_t is not None:
            if t - open_t > KEEP_IN_CUT:
                cuts.append((open_t, t - KEEP_IN_CUT))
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


def seg_names(seg) -> tuple[str, str]:
    return seg if isinstance(seg, tuple) else (f"scene:{seg}", f"end:{seg}")


# ---------------------------------------------------------------- subtitles
def chunks(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;:!?])\s+", text.strip())
    out = []
    lim = 60 if ANDROID else 84
    for p in parts:
        while len(p) > lim:
            cut = p.rfind(", ", 0, lim)
            if cut < 25:
                cut = p.rfind(" ", 0, lim)
            out.append(p[: cut + 1].strip())
            p = p[cut + 1:].strip()
        if p:
            out.append(p)
    return out


def ts(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


# ---------------------------------------------------------------- main
def main() -> None:
    marks = load_marks()
    timeline, srt, clips = [], [], []
    t_cursor = 0.0
    for i, sc in enumerate(SCENES):
        wav, dur = make_tts(i, sc["text"])
        target = LEAD + dur + TAIL
        clip = WORK / f"clip_{i:02d}.mp4"
        speed = 1.0
        if "card" in sc:
            img = WORK / f"card_{sc['card']}.png"
            card(sc["card"], img)
            length = target + (0.6 if sc["card"] == "outro" else 0.0)
            run(["-loop", "1", "-framerate", str(FPS), "-t", f"{length:.3f}", "-i", str(img),
                 "-vf", f"fade=t=in:d=0.5,fade=t=out:st={length - 0.5:.3f}:d=0.5,format=yuv420p",
                 "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-r", str(FPS), str(clip)])
        else:
            intervals = []
            for seg in sc["segments"]:
                intervals += keep_intervals(marks, *seg_names(seg))
            raw_len = sum(b - a for a, b in intervals)
            speed = max(1.0, raw_len / target)
            if speed > MAX_SPEED:
                speed = MAX_SPEED
            length = max(target, raw_len / speed)
            # filter graph: trim từng đoạn giữ lại rồi nối
            fparts, labels = [], []
            for k, (a, b) in enumerate(intervals):
                fparts.append(f"[0:v]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[s{k}]")
                labels.append(f"[s{k}]")
            fparts.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0[cat]")
            chain = f"[cat]setpts=PTS/{speed:.4f},fps={FPS}"
            if ANDROID:
                # màn hình máy 1080x2340 -> vừa chiều cao 1920, hai bên nền xanh nhạt thương hiệu
                chain += ",scale=-2:1920:flags=lanczos,pad=1080:1920:(ow-iw)/2:0:color=0xE3F4EA"
                chain += f",tpad=stop_mode=clone:stop_duration=30,trim=duration={length:.3f}"
            else:
                # Playwright ghi khung 1536x864 (viewport x DSF) ở góc trên-trái canvas 1920x1080
                zx, zy, zw = sc.get("zoom") or (0, 0, 1920)
                k = 0.8
                chain += f",crop={round(zw * k)}:{round(zw * k * 9 / 16)}:{round(zx * k)}:{round(zy * k)}"
                chain += f",scale={W}:{H}:flags=lanczos,tpad=stop_mode=clone:stop_duration=30,trim=duration={length:.3f}"
            chain += f",fade=t=in:d=0.25,fade=t=out:st={length - 0.25:.3f}:d=0.25[v0]"
            fparts.append(chain)
            inputs = ["-i", str(TAKE / ("raw.mp4" if ANDROID else "raw.webm"))]
            last, n_in = "v0", 1
            overlays = []
            if sc.get("title"):
                p = WORK / f"title_{i:02d}.png"
                pill(sc["title"], p, size=30 if ANDROID else 34)
                overlays.append((p, "(W-w)/2", "8") if ANDROID else (p, "34", "30"))
            if sc.get("sample"):
                p = WORK / "sample.png"
                pill("Lịch sử 13 ngày trước: dữ liệu mẫu", p, bg=(180, 83, 9, 235), size=26 if ANDROID else 30)
                overlays.append((p, "(W-w)/2", "100") if ANDROID else (p, "W-w-34", "30"))
            if sc.get("note"):
                p = WORK / f"note_{i:02d}.png"
                pill(sc["note"], p, bg=(30, 41, 59, 225), size=24 if ANDROID else 28, weight=600)
                overlays.append((p, "(W-w)/2", "H-h-560") if ANDROID else (p, "(W-w)/2", "H-h-150"))
            for p, ox, oy in overlays:
                inputs += ["-i", str(p)]
                fparts.append(f"[{last}][{n_in}:v]overlay={ox}:{oy}[v{n_in}]")
                last, n_in = f"v{n_in}", n_in + 1
            run([*inputs, "-filter_complex", ";".join(fparts), "-map", f"[{last}]",
                 "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), str(clip)])
        clips.append(clip)
        start = t_cursor
        # phụ đề: chia theo câu, thời lượng tỉ lệ số ký tự
        cs = chunks(sc.get("en", sc["text"]))
        total_chars = sum(len(c) for c in cs)
        t = start + LEAD
        for c in cs:
            d = dur * len(c) / total_chars
            srt.append((t, t + d - 0.05, c, "card" in sc))
            t += d
        timeline.append({"key": sc["key"], "title": sc.get("title"), "start": round(start, 2),
                         "end": round(start + length, 2), "speed": round(speed, 2), "tts": round(dur, 2),
                         "text": sc["text"], "wav": str(wav)})
        print(f"{sc['key']:10s} start={start:6.1f} len={length:5.1f} speed={speed:.2f} tts={dur:.1f}", flush=True)
        t_cursor += length

    total = t_cursor
    # nối video
    (WORK / "concat.txt").write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    run(["-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", "video.mp4"], cwd=WORK)

    # âm thanh: thuyết minh đặt theo mốc + nhạc nền tổng hợp nhẹ (không dùng nhạc có bản quyền)
    a_inputs, a_parts = [], []
    for k, tl in enumerate(timeline):
        a_inputs += ["-i", tl["wav"]]
        delay = int((tl["start"] + LEAD) * 1000)
        a_parts.append(f"[{k}:a]adelay={delay}|{delay}[a{k}]")
    n = len(timeline)
    a_parts.append(f"{''.join(f'[a{k}]' for k in range(n))}amix=inputs={n}:normalize=0,apad,atrim=duration={total:.3f}[voice]")
    # pad hợp âm C – Am – F – G, mỗi hợp âm 4 s, rất nhỏ
    chord = ("0.5*(sin(2*PI*{a}*t)+sin(2*PI*{b}*t)+sin(2*PI*{c}*t))")
    prog = [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)]
    expr = "+".join(
        f"between(mod(t,16),{4 * j},{4 * j + 4})*" + chord.format(a=a, b=b, c=c) for j, (a, b, c) in enumerate(prog))
    a_parts.append(f"aevalsrc='0.06*({expr})*(0.75+0.25*sin(2*PI*0.25*t))':s=48000:d={total:.3f},"
                   f"lowpass=f=1200,aformat=channel_layouts=stereo,afade=t=in:d=2,afade=t=out:st={total - 3:.3f}:d=3[music]")
    a_parts.append("[voice]asplit=2[v1][v2];[music][v2]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck];"
                   "[v1][duck]amix=inputs=2:normalize=0,alimiter=limit=0.95[aout]")
    run([*a_inputs, "-filter_complex", ";".join(a_parts), "-map", "[aout]", "-c:a", "pcm_s16le", str(WORK / "audio.wav")])

    # phụ đề
    def srt_of(items):
        return "".join(f"{k + 1}\n{ts(a)} --> {ts(b)}\n{c}\n\n" for k, (a, b, c, _) in enumerate(items))
    (OUT / "nutrisnap_demo.srt").write_text(srt_of(srt), encoding="utf-8")
    # bản phụ đề tiếng Việt (theo lời thuyết minh) để tham khảo khi lồng tiếng
    vi = []
    for tl in timeline:
        cs = chunks(tl["text"])
        tot, t0 = sum(len(c) for c in cs), tl["start"] + LEAD
        for c in cs:
            d = tl["tts"] * len(c) / tot
            vi.append((t0, t0 + d - 0.05, c, False))
            t0 += d
    (OUT / "nutrisnap_demo_vi.srt").write_text(srt_of(vi), encoding="utf-8")
    (WORK / "subs.srt").write_text(srt_of(srt), encoding="utf-8")
    style = ("FontName=Inter SemiBold,FontSize=6.6,PrimaryColour=&H00FFFFFF,OutlineColour=&H59101E17,"
             "BackColour=&H00000000,BorderStyle=3,Outline=2.4,Shadow=0,MarginV=6,MarginL=20,MarginR=20,"
             "Alignment=2") if ANDROID else (
             "FontName=Inter,FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H99000000,"
             "BorderStyle=1,Outline=1.6,Shadow=0.8,MarginV=22,Alignment=2")
    run(["-i", "video.mp4", "-i", "audio.wav",
         "-vf", f"subtitles=subs.srt:fontsdir=fonts:force_style='{style}'",
         "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-profile:v", "high", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
         "-shortest", str((OUT / "nutrisnap_demo.mp4").resolve())], cwd=WORK)
    (OUT / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"TOTAL {total:.1f}s")


if __name__ == "__main__":
    fonts = WORK / "fonts"
    fonts.mkdir(exist_ok=True)
    for f in FONT_DIR.glob("Inter-*.ttf"):
        (fonts / f.name).write_bytes(f.read_bytes())
    main()
