"""Storyboard preview: one frame from the middle of every planned shot, labelled, 6x5 per sheet."""
import sys, os, json, subprocess as sp
sys.argv = [sys.argv[0], "plan"]
sys.path.insert(0, os.path.dirname(__file__))
import engine as E, build as B  # build.py = your project's edit decision list
from PIL import Image, ImageDraw, ImageFont
which = os.environ.get("WHICH", "film")
B._LBL.clear(); shots, _ = B.film() if which == "film" else B.trailer()
out = os.path.join(E.WORK, "sheets", "board"); os.makedirs(out, exist_ok=True)
def _font(sz):
    for f in ("arial.ttf", "DejaVuSans.ttf", "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try: return ImageFont.truetype(f, sz)
        except OSError: pass
    return ImageFont.load_default()
font = _font(17); tw, th = 320, 180; cols, rows = 6, 5
tiles = []
for i, s in enumerate(shots):
    mid = (s.tin + s.tout) / 2
    if s.cid.startswith("S:"):
        im = Image.open(E.clip_path(s.cid)).convert("RGB").resize((tw, th))
    else:
        vf = []
        if E.is_hlg(s.cid): vf.append(E.TONEMAP)
        vf.append(f"scale={tw}:{th}:force_original_aspect_ratio=decrease,pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2")
        p = os.path.join(out, "_t.jpg")
        sp.run([E.FF, "-v", "error", "-y", "-ss", f"{mid:.2f}", "-i", E.clip_path(s.cid), "-frames:v", "1", "-vf", ",".join(vf), p], check=True)
        im = Image.open(p).convert("RGB")
    tiles.append((im, f"{i+1} {s.label} {s.cid[-14:]}@{s.tin:.0f}"))
per = cols * rows
for k in range(0, len(tiles), per):
    sheet = Image.new("RGB", (cols * tw, rows * (th + 20)), (20, 20, 20)); d = ImageDraw.Draw(sheet)
    for j, (im, lab) in enumerate(tiles[k:k + per]):
        x, y = (j % cols) * tw, (j // cols) * (th + 20)
        sheet.paste(im, (x, y)); d.text((x + 2, y + th + 1), lab[:38], fill=(255, 220, 0), font=font)
    sheet.save(os.path.join(out, f"{which}_{k // per:02d}.jpg"), quality=78)
print("sheets", (len(tiles) + per - 1) // per)
