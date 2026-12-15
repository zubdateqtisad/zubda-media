"""Build a news reel (1080x1920, 30 fps) from a JSON story file.
Each news slide's on-screen time scales with its word count (7-12 s);
the page theme music plays under every reel.
Usage: python3 scripts/make_reel.py stories/<file>.json reels/<out>.mp4"""
import json, subprocess, sys, os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = lambda w, s: ImageFont.truetype(f"{ROOT}/assets/fonts/IBMPlexSansArabic-{w}.ttf", s, layout_engine=ImageFont.Layout.RAQM)
W, H, FPS = 1080, 1920, 30
BG = (15, 31, 56); WHITE = (255, 255, 255); MUTED = (160, 172, 190); RED = (213, 18, 47); TRACK = (70, 84, 105)
R, L = 984, 96                     # right / left margins
AR = dict(direction="rtl", language="ar")
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

def slide_seconds(s):
    words = len((s["headline"] + " " + s.get("body", "")).split())
    return float(min(12.0, max(7.0, 3.5 + 0.22 * words)))

def wrap(d, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=font, **AR) > width:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + ([cur] if cur else [])

def rtext(d, y, text, font, fill):
    text = re.sub(r"(\d[\d.,]*%)", "\u200e\\1\u200e", text)  # keep 29.9% intact at line ends
    d.text((R, y), text, font=font, fill=fill, anchor="ra", **AR)

def header(d, tag, date):
    rtext(d, 212, tag, F("Bold", 40), WHITE)
    tw = d.textlength(tag, font=F("Bold", 40), **AR)
    cx, cy = R - tw - 28, 238
    d.polygon([(cx, cy - 14), (cx + 14, cy), (cx, cy + 14), (cx - 14, cy)], fill=RED)
    d.text((L, 238), date, font=F("Regular", 30), fill=MUTED, anchor="lm")

def news_slide(s, i, n, date):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    header(d, s["tag"], date)
    hf = F("Bold", 92 if len(s["headline"]) < 60 else 80)
    hl = wrap(d, s["headline"], hf, R - L - 20)
    bf = F("Regular", 40)
    bl = wrap(d, s.get("body", ""), bf, R - L)
    lh, bh = int(hf.size * 1.32), 66
    block = 60 + len(hl) * lh + 40 + len(bl) * bh
    y = max(430, 960 - block // 2)
    rtext(d, y, f"{i} من {n}".translate(AR_DIGITS), F("Regular", 34), MUTED); y += 70
    for ln in hl: rtext(d, y, ln, hf, WHITE); y += lh
    y += 40
    for ln in bl: rtext(d, y, ln, bf, (225, 230, 238)); y += bh
    rtext(d, 1470, "المصدر: " + s["source"], F("Regular", 28), MUTED)
    return im

def title_slide(text, date, tag=None, sub=None):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    if tag: header(d, tag, date)
    f = F("Bold", 100 if not sub else 84)
    lines = wrap(d, text, f, R - L)
    y = 900 - len(lines) * 60
    for ln in lines:
        d.text((W // 2, y), ln, font=f, fill=WHITE, anchor="ma", **AR); y += int(f.size * 1.3)
    if sub:
        y += 30
        for ln in wrap(d, sub, F("Regular", 42), R - L):
            d.text((W // 2, y), ln, font=F("Regular", 42), fill=MUTED, anchor="ma", **AR); y += 66
    d.text((W // 2, 1700), "زبدة اقتصاد", font=F("SemiBold", 40), fill=MUTED, anchor="ma", **AR)
    return im

def main(src, dst):
    st = json.load(open(src, encoding="utf-8"))
    date, news = st["date"], st["slides"]
    n = len(news)
    seq = [(title_slide(st["intro"], date), 2.5, None)]
    for i, s in enumerate(news, 1):
        seq.append((news_slide(s, i, n, date), slide_seconds(s), i - 1))
    seq.append((title_slide(st["outro"], date, sub=st.get("outro_sub")), 4.0, None))
    total = sum(x[1] for x in seq)
    bg = np.array(Image.new("RGB", (W, H), BG), dtype=np.float32)
    seg_w = (R - L - 12 * (n - 1)) / n
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-stream_loop", "-1", "-i", f"{ROOT}/assets/music/zubda-theme.m4a",
        "-filter_complex", f"[1:a]atrim=0:{total},afade=t=in:d=0.8,afade=t=out:st={total-2.5}:d=2.5,volume=0.8[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", dst], stdin=subprocess.PIPE)
    for im, dur, idx in seq:
        arr = np.array(im, dtype=np.float32)
        frames = int(round(dur * FPS))
        for k in range(frames):
            t = k / FPS
            a = min(1.0, t / 0.4, (dur - t) / 0.35) if idx is not None or True else 1.0
            a = max(0.0, a)
            fr = (bg + (arr - bg) * a).astype(np.uint8)
            if idx is not None:   # progress bar (always fully visible)
                pim = Image.fromarray(fr); d = ImageDraw.Draw(pim)
                for j in range(n):
                    x1 = R - j * (seg_w + 12); x0 = x1 - seg_w
                    d.rounded_rectangle([x0, 1530, x1, 1537], 3, fill=TRACK)
                    p = 1.0 if j < idx else (t / dur if j == idx else 0.0)
                    if p > 0: d.rounded_rectangle([x1 - seg_w * p, 1530, x1, 1537], 3, fill=RED)
                fr = np.asarray(pim)
            ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    print(dst, f"{total:.1f}s", [round(x[1], 1) for x in seq])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
