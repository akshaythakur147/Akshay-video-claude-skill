"""Automatic underwater colour balance: per-shot channel levels from sampled frames (LRV proxies)."""
import os, json, subprocess as sp, numpy as np, cv2
FF = os.environ.get("FFMPEG") or __import__("shutil").which("ffmpeg") or "ffmpeg"  # set FFMPEG if not on PATH
D = os.environ["VLOG_SRC"]
CACHE = os.path.join(D, os.environ.get("VLOG_OUT", "YouTube_Vlog_Final"), "_work", "uw_levels.json")
_cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}

def src_for(cid):
    import glob
    lrv = glob.glob(os.path.join(D, f"GL01{cid}.LRV"))
    if lrv: return lrv[0]
    return glob.glob(os.path.join(D, f"G[HX]01{cid}.MP4"))[0]

def grab(cid, t, w=320, h=180):
    raw = sp.run([FF, "-v", "error", "-ss", f"{t:.2f}", "-i", src_for(cid), "-frames:v", "1", "-vf", f"scale={w}:{h}",
                  "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3) if len(raw) == w * h * 3 else None

def levels(cid, a, b, n=6):
    key = f"{cid}:{a:.2f}:{b:.2f}"
    if key in _cache: return _cache[key]
    px = []
    for k in range(n):
        f = grab(cid, a + (k + 0.5) * (b - a) / n)
        if f is not None: px.append(f.reshape(-1, 3))
    px = np.concatenate(px).astype(np.float32) / 255.0
    lo = np.percentile(px, 0.5, axis=0); hi = np.percentile(px, 99.5, axis=0)
    rng_ = np.maximum(hi - lo, 1e-3)
    # stretch each channel to full range, but never more than 3x (the weak red channel would turn to noise)
    span = np.maximum(rng_, rng_.max() / 2.2)
    imin = np.clip(lo, 0, 0.6)
    imax = np.clip(lo + span, imin + 0.15, 1.0)
    res = dict(rimin=float(imin[0]), gimin=float(imin[1]), bimin=float(imin[2]),
               rimax=float(imax[0]), gimax=float(imax[1]), bimax=float(imax[2]))
    _cache[key] = res
    json.dump(_cache, open(CACHE, "w"), indent=0)
    return res

def soften(L, k):
    """k=1 full correction, k=0 none."""
    return {c + "imin": L[c + "imin"] * k for c in "rgb"} | {c + "imax": L[c + "imax"] * k + (1 - k) for c in "rgb"}

def vf(cid, a, b, k=1.0):
    L = soften(levels(cid, a, b), k)
    return ("colorlevels=rimin={rimin:.3f}:gimin={gimin:.3f}:bimin={bimin:.3f}:rimax={rimax:.3f}:gimax={gimax:.3f}:bimax={bimax:.3f}".format(**L)
            + ",eq=saturation=1.0:contrast=1.04,hqdn3d=1.5:1.5:3:3")

def apply_np(img, L):
    x = img.astype(np.float32) / 255.0
    for i, c in enumerate("rgb"):
        x[..., i] = (x[..., i] - L[c + "imin"]) / max(1e-3, L[c + "imax"] - L[c + "imin"])
    x = np.clip(x, 0, 1)
    
    return (x * 255).astype(np.uint8)
