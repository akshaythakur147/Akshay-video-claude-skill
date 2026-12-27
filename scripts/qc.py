import subprocess as sp, json, os, sys, re
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
from engine import FF, WORK, ROOT
import shutil
FP = os.environ.get("FFPROBE") or shutil.which("ffprobe") or os.path.join(os.path.dirname(FF), "ffprobe")
name = sys.argv[1]  # vlog | trailer
mp4 = os.path.join(ROOT, "02_Full_Vlog", os.environ.get("VLOG_FILM", "Vlog.mp4")) if name == "vlog" else os.path.join(ROOT, "01_Trailer", os.environ.get("VLOG_TRAILER", "Trailer_30sec.mp4"))
edl = json.load(open(os.path.join(WORK, f"{name}_edl.json"), encoding="utf-8"))
out = os.path.join(WORK, "qc"); os.makedirs(out, exist_ok=True)

print(sp.run([FP, "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames,sample_rate,channels:format=duration,bit_rate",
              "-of", "compact", mp4], capture_output=True, text=True).stdout)
r = sp.run([FF, "-hide_banner", "-i", mp4, "-vf", "blackdetect=d=0.15:pix_th=0.06", "-af", "silencedetect=n=-45dB:d=1.2,ebur128=peak=true",
            "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
print("BLACK:", re.findall(r"black_start:[\d.]+ black_end:[\d.]+ black_duration:[\d.]+", r))
print("SILENCE:", re.findall(r"silence_start: [\d.]+|silence_end: [\d.]+ \| silence_duration: [\d.]+", r))
summ = r[r.rfind("Summary:"):]
print("LOUDNESS:", " ".join(summ.split()))

# frame from the middle of every shot -> contact sheets with labels
cap = cv2.VideoCapture(mp4)
th = []
for s in edl["shots"]:
    t = s["start"] + s["dur"] * 0.55
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, fr = cap.read()
    if not ok: continue
    fr = cv2.resize(fr, (384, 216))
    cv2.rectangle(fr, (0, 0), (384, 20), (0, 0, 0), -1)
    cv2.putText(fr, f"{s['i']} {t:6.1f}s {s['label'][:22]}", (3, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
    th.append(fr)
cols, rows = 5, 5
for i in range(0, len(th), cols * rows):
    ch = th[i:i + cols * rows]
    while len(ch) < cols * rows: ch.append(np.zeros_like(th[0]))
    sheet = np.vstack([np.hstack(ch[r * cols:(r + 1) * cols]) for r in range(rows)])
    cv2.imwrite(os.path.join(out, f"{name}_shots_{i // 25}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 80])
print("sheets written", len(th))
