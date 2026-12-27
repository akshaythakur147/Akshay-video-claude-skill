"""Prepare photos for the film: 1920x1080 stills (landscape cover-crop, portrait on blurred bg, portrait pairs) and burst flip-books."""
import os, io, sys, json, subprocess as sp
import numpy as np
from PIL import Image, ImageOps, ImageFilter, ImageCms, ImageEnhance
import pillow_heif; pillow_heif.register_heif_opener()
SRC = os.environ["VLOG_SRC"]; W = os.path.join(SRC, os.environ.get("VLOG_OUT", "YouTube_Vlog_Final"), "_work"); OUT = os.path.join(W, "stills")
FF = os.environ.get("FFMPEG") or __import__("shutil").which("ffmpeg") or "ffmpeg"  # set FFMPEG if not on PATH
os.makedirs(OUT, exist_ok=True)
SRGB = ImageCms.createProfile("sRGB")
META = {os.path.splitext(x["FileName"])[0].upper(): x for x in json.load(open(os.path.join(W, "meta.json"), encoding="utf-8"))}
FILES = {os.path.splitext(f)[0].upper(): f for f in os.listdir(SRC) if os.path.splitext(f)[1].upper() in (".HEIC", ".JPG", ".JPEG", ".PNG")}

def load(stem):
    key = stem.upper() if stem.upper() in FILES else ("IMG_" + stem).upper()
    im = Image.open(os.path.join(SRC, FILES[key]))
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im).convert("RGB")
    if icc:
        try: im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), SRGB, outputMode="RGB")
        except Exception: pass
    return im

def cover(im, w, h):
    return ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(0.5, 0.45))

def blur_bg(im):
    bg = cover(im, 480, 270).filter(ImageFilter.GaussianBlur(14)).resize((1920, 1080), Image.LANCZOS)
    return ImageEnhance.Brightness(ImageEnhance.Color(bg).enhance(0.85)).enhance(0.72)

def shadow_paste(bg, fg, x, y):
    sh = Image.new("L", (fg.width + 60, fg.height + 60), 0)
    sh.paste(150, (30, 30, 30 + fg.width, 30 + fg.height)); sh = sh.filter(ImageFilter.GaussianBlur(16))
    bg.paste(Image.new("RGB", sh.size, (0, 0, 0)), (x - 30, y - 22), sh)
    bg.paste(fg, (x, y))

def single(stem, cy=0.45):
    im = load(stem)
    if im.width >= im.height:
        out = ImageOps.fit(im, (1920, 1080), Image.LANCZOS, centering=(0.5, cy))
    else:
        out = blur_bg(im)
        fg = im.resize((round(im.width * 1020 / im.height), 1020), Image.LANCZOS)
        shadow_paste(out, fg, (1920 - fg.width) // 2, 30)
    return out

def pair(a, b):
    ia, ib = load(a), load(b)
    out = blur_bg(ia)
    h = 1000; gap = 28
    fa = cover(ia, 750, h); fb = cover(ib, 750, h)
    x0 = (1920 - (750 * 2 + gap)) // 2
    shadow_paste(out, fa, x0, 40); shadow_paste(out, fb, x0 + 750 + gap, 40)
    return out

def save(im, name): im.save(os.path.join(OUT, name + ".jpg"), quality=93)

def flip(name, stems, per=3, hold=10):
    """flip-book: each burst frame shown `per` frames at 25fps, last frame held `hold` frames"""
    tmp = os.path.join(OUT, "_" + name); os.makedirs(tmp, exist_ok=True)
    n = 0
    for i, s in enumerate(stems):
        im = single(s)
        reps = per + (hold if i == len(stems) - 1 else 0)
        for _ in range(reps):
            im.save(os.path.join(tmp, f"{n:05d}.jpg"), quality=92); n += 1
    sp.run([FF, "-v", "error", "-y", "-framerate", "25", "-i", os.path.join(tmp, "%05d.jpg"), "-c:v", "libx264", "-crf", "14",
            "-pix_fmt", "yuv420p", os.path.join(OUT, name + ".mp4")], check=True)
    for f in os.listdir(tmp): os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    print("flip", name, len(stems), "frames ->", n / 25, "s")

def burst(lo, hi, t0, t1, every=1, portrait=True):
    out = []
    for k, m in META.items():
        if not k.startswith("IMG_") or not os.path.splitext(m["FileName"])[1].upper() in (".HEIC", ".JPG"): continue
        try: num = int(k[4:8])
        except ValueError: continue
        t = m.get("t", "")
        if lo <= num <= hi and t0 <= t[11:19] <= t1:
            out.append((t, k[4:]))
    out.sort()
    return [s for _, s in out][::every]

# Which photos to prepare comes from a JSON file (path in env VLOG_STILLS, default <_work>/stills.json):
# {"singles": ["0809", "0844"], "pairs": [["0809", "0844"]],
#  "flips": [{"name": "flip_swing", "lo": 1700, "hi": 1790, "t0": "14:38:00", "t1": "14:41:00", "every": 2, "per": 3, "hold": 12}]}
CFG = json.load(open(os.environ.get("VLOG_STILLS", os.path.join(W, "stills.json")), encoding="utf-8"))
SINGLES = CFG.get("singles", [])
PAIRS = [tuple(x) for x in CFG.get("pairs", [])]

if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("all", "stills"):
        for s in SINGLES:
            if not os.path.exists(os.path.join(OUT, s + ".jpg")): save(single(s), s)
        for a, b in PAIRS:
            n = f"pair_{a}_{b}"
            if not os.path.exists(os.path.join(OUT, n + ".jpg")): save(pair(a, b), n)
        print("stills done", len(SINGLES), len(PAIRS))
    if what in ("all", "flips"):
        for f in CFG.get("flips", []):
            flip(f["name"], burst(f["lo"], f["hi"], f["t0"], f["t1"], every=f.get("every", 1)), per=f.get("per", 4), hold=f.get("hold", 12))
