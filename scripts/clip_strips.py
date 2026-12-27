import json, os, subprocess, sys, cv2, numpy as np
FF = os.environ.get("FFMPEG") or __import__("shutil").which("ffmpeg") or "ffmpeg"  # set FFMPEG if not on PATH
SRC = os.environ["VLOG_SRC"]; W = os.path.join(SRC, os.environ.get("VLOG_OUT", "YouTube_Vlog_Final"), "_work")
OUT = os.path.join(W, "sheets", "strips"); os.makedirs(OUT, exist_ok=True)
m = json.load(open(os.path.join(W, "meta.json"), encoding="utf-8"))
mov = [x for x in m if x.get("kind") == "video" or x["FileName"].lower().endswith((".mp4", ".mov", ".m4v", ".mkv"))]
def ct(x): return (x.get("CreateDate") or x.get("CreationDate") or "")
mov.sort(key=ct)
TW, TH = 240, 135
def grab(path, t, rot):
    p = subprocess.run([FF, "-v", "error", "-ss", "%.2f" % t, "-i", path, "-frames:v", "1",
        "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2" % (TW, TH, TW, TH),
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    if len(p.stdout) != TW*TH*3: return np.zeros((TH, TW, 3), np.uint8)
    return np.frombuffer(p.stdout, np.uint8).reshape(TH, TW, 3)
rows = []; day = None; idx = 0
def flush():
    global rows, idx
    if rows:
        cv2.imwrite(os.path.join(OUT, "%s_%02d.jpg" % (day, idx)), np.vstack(rows), [1, 70]); idx += 1; rows = []
for x in mov:
    d = ct(x)[:10].replace(":", "")
    if d != day: flush(); day = d; idx = 0
    dur = float(x.get("Duration") or 0); path = os.path.join(SRC, x["FileName"])
    n = 6; ts = [dur * (i + 0.5) / n for i in range(n)]
    fr = [grab(path, t, 0) for t in ts]
    lab = np.zeros((TH, 200, 3), np.uint8)
    cv2.putText(lab, os.path.splitext(x["FileName"])[0][-8:], (8, 45), 0, 0.9, (255, 255, 255), 2)
    cv2.putText(lab, ct(x)[11:16], (8, 85), 0, 0.9, (200, 200, 200), 2)
    cv2.putText(lab, "%.0fs" % dur, (8, 120), 0, 0.9, (0, 220, 255), 2)
    rows.append(np.hstack([lab] + fr))
    if len(rows) == 10: flush()
    print(x["FileName"], flush=True)
flush(); print("STRIPS DONE")
