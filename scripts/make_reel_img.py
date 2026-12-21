"""Variant of make_reel.py (test, owner 21.12.2026): each news slide shows a photo in the top
half and the news text in the bottom half. Intro, header, bars, outro and music are unchanged.
Each slide in the story may add: "image" (path relative to the repo, e.g.
assets/news_images/<country>-<date>-<n>.jpg) and "image_credit" (author + licence, shown small on
the photo when the licence requires it). A slide without "image" keeps the text in the bottom half and leaves
the top half plain (owner, 21.12.2026: the owner sends the missing photo by email).
Usage: python3 scripts/make_reel_img.py stories/<file>.json reels/<out>.mp4"""
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageOps
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_reel as m

IMG_H = 900          # photo occupies y 0..IMG_H, fading into the background
FADE = 260           # bottom fade height
TOP_SHADE = 460      # darken the top so the header stays readable

def _photo(path):
    im = ImageOps.fit(Image.open(path).convert("RGB"), (m.W, IMG_H), Image.LANCZOS, centering=(0.5, 0.5))
    a = np.asarray(im, dtype=np.float32)
    bg = np.array(m.BG, dtype=np.float32)
    y = np.arange(IMG_H, dtype=np.float32)[:, None, None]
    t = np.clip((y - 120) / (TOP_SHADE - 120), 0, 1); top = 0.3 + 0.7 * t * t * (3 - 2 * t)  # dark behind the header
    a = bg + (a - bg) * top
    fade = np.clip((IMG_H - y) / FADE, 0, 1); fade = fade * fade * (3 - 2 * fade)
    a = bg + (a - bg) * fade
    return a

def news_layer(s, i, n):
    base = Image.new("RGB", (m.W, m.H), m.BG)
    if s.get("image"):
        arr = np.asarray(base, dtype=np.float32).copy()
        arr[:IMG_H] = _photo(os.path.join(m.ROOT, s["image"]))
        base = Image.fromarray(arr.astype(np.uint8))
    d = ImageDraw.Draw(base)
    if s.get("image_credit"):
        cf = m.F("Regular", 22); cy = IMG_H - FADE + 70
        d.text((m.L + 2, cy + 2), s["image_credit"], font=cf, fill=(0, 0, 0), anchor="la")
        d.text((m.L, cy), s["image_credit"], font=cf, fill=(230, 235, 242), anchor="la")
    hf = m.F("Bold", 78 if len(s["headline"]) < 45 else 68)
    hl = m.wrap(d, s["headline"], hf, m.R - m.L - 20)
    bf = m.F("Regular", 36); bl = m.wrap(d, s.get("body", ""), bf, m.R - m.L)
    lh, bh = int(hf.size * 1.3), 58
    block = 60 + len(hl) * lh + 28 + len(bl) * bh
    y = IMG_H - 30                      # text starts right under the photo
    m.rtext(d, y, f"{i} من {n}".translate(m.AR_DIGITS), m.F("Regular", 32), m.MUTED); y += 60
    for ln in hl: m.rtext(d, y, ln, hf, m.WHITE); y += lh
    y += 28
    for ln in bl: m.rtext(d, y, ln, bf, m.BODY); y += bh
    m.rtext(d, 1470, "المصدر: " + s["source"], m.F("Regular", 28), m.MUTED)
    return np.asarray(base, dtype=np.float32)

m.news_layer = news_layer

if __name__ == "__main__":
    m.main(sys.argv[1], sys.argv[2])
