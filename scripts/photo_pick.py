import json, os, cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
W = os.path.join(os.environ["VLOG_SRC"], os.environ.get("VLOG_OUT", "YouTube_Vlog_Final"), "_work")
meta = json.load(open(os.path.join(W, "meta.json"), encoding="utf-8"))
EXCL = set(x.strip().upper() for x in os.environ.get("VLOG_EXCLUDE", "").split(","))
DATES = tuple(os.environ.get("VLOG_DATES", "").split(",")) if os.environ.get("VLOG_DATES") else ("",)  # e.g. 2023:04 or 2023:04:02,2023:04:03  # file stems to skip, e.g. IMG_0001,IMG_0002
rows = []
for r in meta:
    st, ext = os.path.splitext(r["FileName"])
    if ext.upper() not in (".HEIC", ".HEIF", ".JPG", ".JPEG", ".PNG") or not r.get("t", "").startswith(DATES) or st.upper() in EXCL: continue
    if "Screenshot" in str(r.get("UserComment", "")): continue   # phone screenshots
    p = os.path.join(W, "thumbs", st + ".jpg")
    im = cv2.imread(p)
    if im is None: continue
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    sharp = cv2.Laplacian(g, cv2.CV_64F).var()
    sm = cv2.resize(g, (9, 8)); h = (sm[:, 1:] > sm[:, :-1]).flatten()
    rows.append(dict(f=st, t=r["t"], sharp=sharp, bright=g.mean(), h=h, por=im.shape[0] > im.shape[1], fn=r["FileName"]))
rows.sort(key=lambda x: x["t"])
def secs(t): d, hms = t[8:10], t[11:19]; h, m, s = map(int, hms.split(":")); return int(d) * 86400 + h * 3600 + m * 60 + s
groups = []
for r in rows:
    if groups:
        g = groups[-1]; last = g[-1]
        if secs(r["t"]) - secs(last["t"]) < 90 and np.count_nonzero(r["h"] != last["h"]) < 26:
            g.append(r); continue
    groups.append([r])
best = []
for g in groups:
    b = max(g, key=lambda x: x["sharp"] - (400 if x["bright"] < 40 else 0))
    b["n"] = len(g); best.append(b)
print(len(rows), "photos ->", len(best), "moments")
json.dump([{k: v for k, v in b.items() if k != "h"} for b in best], open(os.path.join(W, "photo_picks.json"), "w"), indent=0)
font = ImageFont.truetype("arial.ttf", 18)
per = 60; cols = 10; tw, th = 192, 150
os.makedirs(os.path.join(W, "sheets", "picks"), exist_ok=True)
for si in range(0, len(best), per):
    sheet = Image.new("RGB", (cols * tw, (per // cols) * (th + 22)), (20, 20, 20)); d = ImageDraw.Draw(sheet)
    for i, b in enumerate(best[si:si + per]):
        im = Image.open(os.path.join(W, "thumbs", b["f"] + ".jpg")); im.thumbnail((tw, th))
        x, y = (i % cols) * tw, (i // cols) * (th + 22)
        sheet.paste(im, (x + (tw - im.width) // 2, y))
        d.text((x + 3, y + th + 1), f"{b['t'][5:10].replace(':','')} {b['t'][11:16]} {b['f'][4:]} x{b['n']}{' P' if b['por'] else ''}", fill=(255, 220, 0), font=font)
    sheet.save(os.path.join(W, "sheets", "picks", f"p{si // per:02d}.jpg"), quality=80)
