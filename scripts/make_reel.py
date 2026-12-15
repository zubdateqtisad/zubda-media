"""Build a news reel exactly to spec.json. The story file supplies only the news;
intro (country name large, then shrinking into the header), header, progress bars,
outro ("هذه أهم أخبار ... اليوم" + "نلقاكم غداً الساعة 9 صباحاً بتوقيت مسقط") and music
are fixed here and cannot be skipped.
Usage: python3 scripts/make_reel.py stories/<file>.json reels/<out>.mp4"""
import json, subprocess, sys, os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = json.load(open(f"{ROOT}/spec.json", encoding="utf-8"))
F = lambda w, s: ImageFont.truetype(f"{ROOT}/assets/fonts/IBMPlexSansArabic-{w}.ttf", s, layout_engine=ImageFont.Layout.RAQM)
W, H, FPS = SPEC["video"]["width"], SPEC["video"]["height"], SPEC["video"]["fps"]
BG = (15, 31, 56); WHITE = (255, 255, 255); MUTED = (160, 172, 190); TRACK = (70, 84, 105); BODY = (225, 230, 238)
R, L = 984, 96
HEADER_Y = 238; BAR_Y = 1530
AR = dict(direction="rtl", language="ar")
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

def slide_seconds(s):
    c = SPEC["slide_seconds"]
    words = len((s["headline"] + " " + s.get("body", "")).split())
    return float(min(c["max"], max(c["min"], c["base"] + c["per_word"] * words)))

def fix(text):  # keep "29.9%" whole wherever the line breaks
    return "\u200f" + re.sub(r"(\d[\d.,]*%)", "\u200e\\1\u200e", text)  # RLM: keep RTL order; LRM: keep 29.9% whole

def wrap(d, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and d.textlength(fix(t), font=font, **AR) > width:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + ([cur] if cur else [])

def rtext(d, y, text, font, fill):
    d.text((R, y), fix(text), font=font, fill=fill, anchor="ra", **AR)

def badge(name, color, scale):
    """Country name + diamond as RGBA image (diamond on the right, as agreed)."""
    f = F("Bold", int(40 * scale)); dd = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw = int(dd.textlength(name, font=f, **AR)); r = int(14 * scale); gap = int(28 * scale)
    w, h = tw + gap + r + 4, int(f.size * 1.6)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((tw, h // 2), name, font=f, fill=WHITE + (255,), anchor="rm", **AR)
    cx, cy = tw + gap, h // 2
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=tuple(color) + (255,))
    return im, (cx, cy)   # anchor = diamond centre

def content(lines_fn):
    im = Image.new("RGB", (W, H), BG); lines_fn(ImageDraw.Draw(im)); return np.asarray(im, dtype=np.float32)

def news_layer(s, i, n):
    def draw(d):
        hf = F("Bold", 92 if len(s["headline"]) < 45 else 80)
        hl = wrap(d, s["headline"], hf, R - L - 20)
        bf = F("Regular", 40); bl = wrap(d, s.get("body", ""), bf, R - L)
        lh, bh = int(hf.size * 1.32), 66
        block = 70 + len(hl) * lh + 40 + len(bl) * bh
        y = max(430, 960 - block // 2)
        rtext(d, y, f"{i} من {n}".translate(AR_DIGITS), F("Regular", 34), MUTED); y += 70
        for ln in hl: rtext(d, y, ln, hf, WHITE); y += lh
        y += 40
        for ln in bl: rtext(d, y, ln, bf, BODY); y += bh
        rtext(d, 1470, "المصدر: " + s["source"], F("Regular", 28), MUTED)
    return content(draw)

def outro_layer(country, sources, next_time):
    o = SPEC["outro"]
    def draw(d):
        hf = F("Bold", 92); y = 560
        for ln in wrap(d, o["headline"].format(country=country), hf, R - L - 20): rtext(d, y, ln, hf, WHITE); y += 121
        y += 30
        for ln in wrap(d, o["sub"].format(next_time=next_time), F("Regular", 42), R - L - 200): rtext(d, y, ln, F("Regular", 42), BODY); y += 66
        rtext(d, 1470, "المصادر: " + "، ".join(dict.fromkeys(sources)), F("Regular", 28), MUTED)
    return content(draw)

def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)

def main(src, dst):
    st = json.load(open(src, encoding="utf-8"))
    ctry = SPEC["countries"][st["country"]]; name, color = ctry["name"], tuple(ctry["color"])
    news = st["slides"]; n = len(news); date = st["date"]
    it = SPEC["intro"]; big = it["scale"]
    badge_big, anc_big = badge(name, color, big)
    badge_small, anc_small = badge(name, color, 1.0)
    # final header position: diamond centre at the same spot as the agreed template
    tw_small = badge_small.width - (anc_small[0] - 0) - 0
    final_anchor = (R - (badge_small.width - anc_small[0]) + (badge_small.width - anc_small[0]), HEADER_Y)
    final_left = (R - badge_small.width + 4, HEADER_Y - badge_small.height // 2)
    start_left = ((W - badge_big.width) // 2, H // 2 - badge_big.height // 2 - 60)

    bgimg = Image.new("RGB", (W, H), BG); bgarr = np.asarray(bgimg, dtype=np.float32)
    seq = [("intro", None, it["hold_seconds"] + it["shrink_seconds"] + 0.3)]
    for i, s in enumerate(news, 1): seq.append(("news", news_layer(s, i, n), slide_seconds(s)))
    seq.append(("outro", outro_layer(name, [s["source"] for s in news], ctry["next_time"]), SPEC["outro"]["seconds"]))
    total = sum(x[2] for x in seq)
    seg_w = (R - L - 12 * (n - 1)) / n
    df = F("Regular", 30)

    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-stream_loop", "-1", "-i", f"{ROOT}/{SPEC['music']}",
        "-filter_complex", f"[1:a]atrim=0:{total},afade=t=in:d=0.8,afade=t=out:st={total-2.5}:d=2.5,volume=0.8[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", dst], stdin=subprocess.PIPE)

    def chrome(im, t_intro_done, bars_progress, chrome_alpha):
        d = ImageDraw.Draw(im)
        if chrome_alpha > 0:
            c = tuple(int(BG[k] + (MUTED[k] - BG[k]) * chrome_alpha) for k in range(3))
            d.text((L, HEADER_Y), date, font=df, fill=c, anchor="lm")
            tc = tuple(int(BG[k] + (TRACK[k] - BG[k]) * chrome_alpha) for k in range(3))
            cc = tuple(int(BG[k] + (color[k] - BG[k]) * chrome_alpha) for k in range(3))
            for j in range(n):
                x1 = R - j * (seg_w + 12); x0 = x1 - seg_w
                d.rounded_rectangle([x0, BAR_Y, x1, BAR_Y + 7], 3, fill=tc)
                p = bars_progress[j]
                if p > 0: d.rounded_rectangle([x1 - seg_w * p, BAR_Y, x1, BAR_Y + 7], 3, fill=cc)

    for kind, layer, dur in seq:
        frames = int(round(dur * FPS))
        idx = [k for k, x in enumerate(seq) if x[0] == "news" and x[1] is layer]
        for k in range(frames):
            t = k / FPS
            if kind == "intro":
                im = bgimg.copy()
                p = ease((t - it["hold_seconds"]) / it["shrink_seconds"])
                s = big + (1 - big) * p
                bw, bh = int(badge_small.width * s), int(badge_small.height * s)
                b = badge_big.resize((bw, bh), Image.LANCZOS) if p < 1 else badge_small
                x = int(start_left[0] + (final_left[0] - start_left[0]) * p) if p < 1 else final_left[0]
                y = int(start_left[1] + (final_left[1] - start_left[1]) * p) if p < 1 else final_left[1]
                if p < 1:  # keep it centred while large, glide to header
                    cx0 = (W - badge_big.width * s / big) / 2; cx1 = final_left[0]
                    x = int(cx0 + (cx1 - cx0) * p)
                    cy0 = H / 2 - 60 - bh / 2; cy1 = final_left[1]
                    y = int(cy0 + (cy1 - cy0) * p)
                im.paste(b, (x, y), b)
                chrome(im, False, [0] * n, ease((t - it["hold_seconds"] - it["shrink_seconds"] + 0.1) / 0.3))
            else:
                a = max(0.0, min(1.0, t / 0.4, (dur - t) / 0.35))
                fr = (bgarr + (layer - bgarr) * a).astype(np.uint8)
                im = Image.fromarray(fr)
                im.paste(badge_small, final_left, badge_small)
                if kind == "news":
                    cur = idx[0] - 1
                    prog = [1.0 if j < cur else (t / dur if j == cur else 0.0) for j in range(n)]
                else:
                    prog = [1.0] * n
                chrome(im, True, prog, 1.0)
            ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait()
    print(dst, f"{total:.1f}s", [round(x[2], 1) for x in seq])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
