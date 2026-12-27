"""Step 1 - inventory a footage folder (any camera: iPhone, GoPro, Android, DSLR).
Writes <out>/_work/meta.json, <out>/_work/thumbs/<stem>.jpg (photos) and prints a day-by-day table.
Uses ffprobe for video facts (duration, rotation, HDR) and ExifTool, if installed, for dates/GPS/camera model
(falls back to ffprobe/Pillow EXIF). Env: VLOG_SRC (required), VLOG_OUT (default YouTube_Vlog_Final)."""
import os, sys, json, shutil, subprocess as sp, collections, datetime
SRC = os.environ["VLOG_SRC"]; ROOT = os.path.join(SRC, os.environ.get("VLOG_OUT", "YouTube_Vlog_Final")); W = os.path.join(ROOT, "_work")
FF = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
FP = os.environ.get("FFPROBE") or shutil.which("ffprobe") or os.path.join(os.path.dirname(FF), "ffprobe")
EXIF = os.environ.get("EXIFTOOL") or shutil.which("exiftool")
VID = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mts"); PIC = (".jpg", ".jpeg", ".heic", ".heif", ".png", ".dng")
os.makedirs(os.path.join(W, "thumbs"), exist_ok=True)
files = sorted(f for f in os.listdir(SRC) if f.lower().endswith(VID + PIC) and not f.startswith("."))
print(len(files), "media files", "| exiftool:", "yes" if EXIF else "NO (dates/GPS less reliable - install ExifTool)", flush=True)

ex = {}
if EXIF:
    for i in range(0, len(files), 200):
        r = sp.run([EXIF, "-json", "-n", "-q", "-FileName", "-CreationDate", "-DateTimeOriginal", "-CreateDate",
                    "-OffsetTimeOriginal", "-GPSLatitude", "-GPSLongitude", "-Model", "-UserComment", "-ImageWidth", "-ImageHeight"]
                   + [os.path.join(SRC, f) for f in files[i:i + 200]], capture_output=True, text=True, encoding="utf-8", errors="ignore")
        for x in json.loads(r.stdout or "[]"): ex[x["FileName"]] = x

def norm_time(v):
    if not v or not isinstance(v, str) or v.startswith("0000"): return ""
    return v[:19].replace("-", ":").replace("T", " ")

def probe(f):
    r = sp.run([FP, "-v", "error", "-show_entries", "format=duration:format_tags=creation_time:stream=codec_type,codec_name,width,height,"
                "r_frame_rate,color_transfer:stream_side_data=rotation:stream_tags=rotate", "-of", "json", os.path.join(SRC, f)],
               capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return json.loads(r.stdout or "{}")

rows = []
for n, f in enumerate(files):
    x = ex.get(f, {}); row = dict(FileName=f)
    t = norm_time(x.get("CreationDate")) or norm_time(x.get("DateTimeOriginal")) or norm_time(x.get("CreateDate"))
    row.update(Model=x.get("Model"), UserComment=str(x.get("UserComment") or ""), GPSLatitude=x.get("GPSLatitude"), GPSLongitude=x.get("GPSLongitude"))
    if f.lower().endswith(VID):
        p = probe(f); v = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"), {})
        a = any(s.get("codec_type") == "audio" for s in p.get("streams", []))
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd: rot = int(abs(float(sd["rotation"]))) % 360
        rot = rot or int(v.get("tags", {}).get("rotate", 0) or 0)
        tr = v.get("color_transfer", "")
        num, den = (v.get("r_frame_rate", "0/1") + "/1").split("/")[:2]
        row.update(kind="video", Duration=float(p.get("format", {}).get("duration") or 0), Width=v.get("width"), Height=v.get("height"),
                   FPS=round(float(num) / float(den or 1), 2), Codec=v.get("codec_name"), Audio=a, Rotation=rot,
                   TransferCharacteristics=18 if tr == "arib-std-b67" else 16 if tr == "smpte2084" else 1)
        if not t:
            ct = p.get("format", {}).get("tags", {}).get("creation_time", "")
            t = norm_time(ct); row["TimeIsUTC"] = bool(t)
    else:
        row["kind"] = "photo"
        th = os.path.join(W, "thumbs", os.path.splitext(f)[0] + ".jpg")
        if not os.path.exists(th):
            try:
                from PIL import Image, ImageOps
                try: import pillow_heif; pillow_heif.register_heif_opener()
                except ImportError: pass
                im = ImageOps.exif_transpose(Image.open(os.path.join(SRC, f))).convert("RGB"); im.thumbnail((480, 480)); im.save(th, quality=85)
                if not t:
                    e = Image.open(os.path.join(SRC, f)).getexif(); t = norm_time(e.get(36867) or e.get(306))
            except Exception as err:
                print("  thumb failed", f, str(err)[:60])
    if not t:
        t = datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(SRC, f))).strftime("%Y:%m:%d %H:%M:%S"); row["TimeFromFileDate"] = True
    row["t"] = row["CreateDate"] = t
    rows.append(row)
    if n % 100 == 0: print(" ", n, "/", len(files), flush=True)
json.dump(rows, open(os.path.join(W, "meta.json"), "w", encoding="utf-8"), indent=0, ensure_ascii=False)

days = collections.defaultdict(lambda: dict(v=0, p=0, sec=0.0, gps=0, first="", last=""))
for r in rows:
    d = days[r["t"][:10]]; d["v" if r["kind"] == "video" else "p"] += 1; d["sec"] += r.get("Duration", 0) or 0
    d["gps"] += r.get("GPSLatitude") is not None; tt = r["t"][11:16]
    d["first"] = min(d["first"] or tt, tt); d["last"] = max(d["last"], tt)
print("\nDate        Day  Videos  Photos  Video-min  GPS  Time")
for k in sorted(days):
    d = days[k]
    try: wd = datetime.datetime.strptime(k, "%Y:%m:%d").strftime("%a")
    except ValueError: wd = "?"
    print(f"{k}  {wd}  {d['v']:6d}  {d['p']:6d}  {d['sec']/60:9.1f}  {d['gps']:3d}  {d['first']}-{d['last']}")
fd = sum(1 for r in rows if r.get("TimeFromFileDate"))
if fd: print(f"\nWARNING: {fd} files had no capture date; used file date (often the COPY date, not the shooting date).")
print("meta.json written:", os.path.join(W, "meta.json"))
