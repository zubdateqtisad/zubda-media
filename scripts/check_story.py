"""Validate a story file (and optionally its rendered reel) against spec.json.
Exit code 0 = passes; otherwise prints every violation. The daily run must not
email or publish anything that fails this check.
Usage: python3 scripts/check_story.py stories/X.json [reels/X.mp4]"""
import json, sys, os, subprocess
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = json.load(open(f"{ROOT}/spec.json", encoding="utf-8"))
MUSCAT = timezone(timedelta(hours=4))

def _words(t):
    import re
    t = re.sub(r"[ًٌٍَُِّْـ]", "", t).replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return {w[2:] if w.startswith("ال") and len(w) > 4 else w for w in re.findall(r"[\w%.,]+", t) if len(w) > 2}

def repeats(story_path, st):
    """No news item may repeat one used in an earlier reel of the same country (owner, 19.12.2026):
    same source url, or a non-stocks headline that overlaps an earlier one by 30%+ of its words."""
    errs = []; d = os.path.dirname(os.path.abspath(story_path)); me = os.path.basename(story_path)
    for f in sorted(os.listdir(d)):
        if not (f.startswith(st.get("country", "") + "-") and f.endswith(".json")) or f >= me: continue
        old = json.load(open(os.path.join(d, f), encoding="utf-8")).get("slides", [])
        for i, s in enumerate(st.get("slides", []), 1):
            for o in old:
                if s.get("url") and s.get("url") == o.get("url"):
                    errs.append(f"slide {i}: same source url as {f}: {o.get('headline')}")
                elif s.get("category") != "stocks" and o.get("category") != "stocks":
                    a, b = _words(s.get("headline", "") + " " + s.get("body", "")), _words(o.get("headline", "") + " " + o.get("body", ""))
                    if a and b and len(a & b) / min(len(a), len(b)) >= 0.3:
                        errs.append(f"slide {i}: looks like an item already used in {f}: {o.get('headline')}")
    return errs

def check(story_path, reel_path=None):
    st = json.load(open(story_path, encoding="utf-8")); errs = []
    now = datetime.now(MUSCAT)
    if st.get("country") not in SPEC["countries"]: errs.append(f"unknown country {st.get('country')}")
    if st.get("date") != now.strftime("%d.%m.%Y"): errs.append(f"date {st.get('date')} is not today {now:%d.%m.%Y} (Muscat)")
    sl = st.get("slides", [])
    if len(sl) != SPEC["slides_per_reel"]: errs.append(f"{len(sl)} slides, need {SPEC['slides_per_reel']}")
    kw = SPEC["stocks"]["keywords"]; lim = SPEC["text_limits"]
    stock_idx = [i for i, s in enumerate(sl, 1) if s.get("category") == "stocks"]
    if SPEC["stocks"]["exactly_one"] and len(stock_idx) != 1: errs.append(f"need exactly one stocks slide, found {len(stock_idx)}")
    if stock_idx and stock_idx[0] != SPEC["stocks"]["must_be_slide"]: errs.append(f"stocks slide must be slide {SPEC['stocks']['must_be_slide']}")
    cats = [s.get("category") for s in sl]
    if len(set(cats)) != len(cats): errs.append(f"categories repeat: {cats}")
    for i, s in enumerate(sl, 1):
        for f in ("headline", "body", "source", "url", "published", "category"):
            if not s.get(f): errs.append(f"slide {i}: missing {f}")
        if s.get("image") and not os.path.exists(os.path.join(ROOT, s["image"])): errs.append(f"slide {i}: image file not found {s['image']}")
        if len(s.get("headline", "")) > lim["headline_chars"]: errs.append(f"slide {i}: headline too long")
        if len(s.get("body", "")) > lim["body_chars"]: errs.append(f"slide {i}: body too long")
        if s.get("category") != "stocks":
            hits = [k for k in kw if k in s.get("headline", "") + " " + s.get("body", "")]
            if hits: errs.append(f"slide {i}: stock-market words outside the stocks slide: {hits}")
        try:
            pub = datetime.fromisoformat(s.get("published", "")).replace(tzinfo=MUSCAT) if len(s.get("published","")) > 10 else \
                  datetime.fromisoformat(s.get("published", "") + "T23:59").replace(tzinfo=MUSCAT)
            limit = SPEC["stocks"]["freshness_hours"] if s.get("category") == "stocks" else SPEC["freshness_hours"]
            if len(s.get("published", "")) <= 10: limit += 24
            if now - pub > timedelta(hours=limit):
                errs.append(f"slide {i}: published {s.get('published')} is older than {limit}h")
        except ValueError:
            errs.append(f"slide {i}: bad published value {s.get('published')!r} (use YYYY-MM-DDTHH:MM, Muscat time)")
    errs += repeats(story_path, st)
    cap = os.path.splitext(story_path)[0] + ".caption.txt"
    if not os.path.exists(cap): errs.append(f"missing caption file {cap}")
    if reel_path:
        p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                                       "-of", "json", reel_path], capture_output=True, text=True).stdout)
        v = [x for x in p["streams"] if x["codec_type"] == "video"]; a = [x for x in p["streams"] if x["codec_type"] == "audio"]
        if not v or (v[0]["width"], v[0]["height"]) != (SPEC["video"]["width"], SPEC["video"]["height"]): errs.append("reel is not 1080x1920")
        if not a: errs.append("reel has no music track")
        d = float(p["format"]["duration"])
        if not SPEC["video"]["min_seconds"] <= d <= SPEC["video"]["max_seconds"]: errs.append(f"reel length {d:.1f}s outside spec")
    return errs

if __name__ == "__main__":
    e = check(*sys.argv[1:])
    print("PASS" if not e else "FAIL\n- " + "\n- ".join(e)); sys.exit(1 if e else 0)
