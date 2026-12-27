"""Timeline render engine.
Video: ffmpeg decode (+grade) -> numpy/OpenCV geometry & transitions -> one continuous master encode.
Audio: per-shot dialogue extraction -> sample-accurate numpy timeline -> music with dialogue ducking + SFX.
Text: ASS subtitles/graphics burned in the final pass (libass handles Devanagari shaping)."""
import subprocess as sp, numpy as np, cv2, os, json, math, sys
from scipy.io import wavfile
from scipy import signal

FF = os.environ.get("FFMPEG") or __import__("shutil").which("ffmpeg") or "ffmpeg"  # set FFMPEG if not on PATH
SRC = os.environ["VLOG_SRC"]  # footage folder
OUT_NAME = os.environ.get("VLOG_OUT", "YouTube_Vlog_Final")
ROOT = os.path.join(SRC, OUT_NAME)
WORK = os.path.join(ROOT, "_work")
MUSIC = os.path.join(ROOT, "03_Project_Assets", "music")
FONTS = os.path.join(ROOT, "03_Project_Assets", "graphics", "fonts")
W, H, FPS, SR = 1920, 1080, 25, 48000

# ----------------------------------------------------------------- grades
BASE = "eq=contrast=1.07:saturation=1.14:gamma=0.98,colorbalance=rs=0.015:bs=-0.015:rh=0.01:bh=-0.02"
GRADES = {
    "day":     BASE + ",curves=master='0/0.02 0.25/0.23 0.75/0.78 1/0.98'",
    "shade":   "eq=contrast=1.06:saturation=1.16:brightness=0.025:gamma=1.04,colorbalance=rs=0.02:bs=-0.02,curves=master='0/0.02 0.25/0.24 0.75/0.79 1/0.98'",
    "warm":    "eq=contrast=1.08:saturation=1.18:gamma=0.98,colorbalance=rs=0.03:gs=0.005:bs=-0.03:rh=0.03:bh=-0.03,curves=master='0/0.02 0.5/0.5 1/0.98'",
    "dusk":    "eq=contrast=1.05:saturation=1.22:brightness=0.03:gamma=1.18,colorbalance=rs=0.02:bs=0.01:rm=0.02:bm=0.0,hqdn3d=2:2:4:4",
    "beachnight": "eq=contrast=1.04:saturation=1.15:brightness=0.06:gamma=1.45,hqdn3d=3:3:6:6,colorbalance=bs=0.02:rh=0.02",
    "night":   "eq=contrast=1.06:saturation=1.12:brightness=0.015:gamma=1.12,hqdn3d=2.5:2.5:5:5,colorbalance=rs=0.01:bs=0.015",
    "neon":    "eq=contrast=1.04:saturation=0.85:gamma=1.0,colorbalance=gs=-0.04:rs=0.02:bs=0.02,hqdn3d=1.5:1.5:3:3",
    "none":    "null",
}

import glob as _glob, json as _json
STILLS = os.path.join(WORK, "stills")
_META = None
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mts")
def _load_meta():
    global _META
    if _META is None:
        rows = _json.load(open(os.path.join(WORK, "meta.json"), encoding="utf-8"))
        _META = {}
        for x in rows:
            if x["FileName"].lower().endswith(VIDEO_EXT):
                stem = os.path.splitext(os.path.basename(x["FileName"]))[0].upper()
                _META[stem] = x
                if stem.startswith("IMG_"): _META.setdefault(stem[4:], x)   # iPhone: "1234" == IMG_1234
    return _META
def meta(cid):
    """cid = file stem (e.g. GH011316, IMG_1234 or just 1234); "S:name"/"Q:name" = prepared still/flip-book."""
    if cid.startswith(("S:", "Q:")): return {}
    return _load_meta().get(cid.upper(), {})
def clip_path(cid):
    if cid.startswith("S:"): return os.path.join(STILLS, cid[2:] + ".jpg")
    if cid.startswith("Q:"): return os.path.join(STILLS, cid[2:] + ".mp4")
    m = meta(cid)
    if not m: raise KeyError(f"clip {cid} not in meta.json - run discover.py first")
    return os.path.join(SRC, m["FileName"])
def is_still(cid): return cid.startswith("S:")
def is_hlg(cid): return meta(cid).get("TransferCharacteristics") in (16, 18)
def is_portrait(cid):
    m = meta(cid); return m.get("Rotation") in (90, 270)
TONEMAP = "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.35:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
FIT_LAND = "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080"
FIT_PORT = ("split[a][b];[a]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,gblur=sigma=40,eq=brightness=-0.12:saturation=0.8[bg];"
            "[b]scale=-2:1080:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:0")
# ----------------------------------------------------------------- helpers
def ease(x, kind="io"):
    x = min(max(x, 0.0), 1.0)
    if kind == "lin": return x
    if kind == "out": return 1 - (1 - x) ** 3
    if kind == "in": return x ** 3
    return 3 * x * x - 2 * x * x * x

def kf_value(kfs, t, idx):
    """kfs: list of (t, z, cx, cy[, ease]) sorted; linear segments with easing; steps if equal t."""
    if t <= kfs[0][0]: return kfs[0][idx]
    for a, b in zip(kfs, kfs[1:]):
        if a[0] <= t <= b[0]:
            if b[0] - a[0] < 1e-6: return b[idx]
            e = ease((t - a[0]) / (b[0] - a[0]), b[4] if len(b) > 4 else "io")
            return a[idx] + (b[idx] - a[idx]) * e
    return kfs[-1][idx]

def decode(cid, tin, dur, speed, grade, extra_vf=None):
    if is_still(cid):
        vf = [FIT_LAND, GRADES[grade]]
        if extra_vf: vf.append(extra_vf)
        vf.append("format=yuv420p")
        cmd = [FF, "-v", "error", "-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", clip_path(cid),
               "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]
    else:
        vf = [f"setpts=(PTS-STARTPTS)/{speed}", f"fps={FPS}"]
        if is_hlg(cid): vf.append(TONEMAP)
        vf.append(FIT_PORT if is_portrait(cid) else FIT_LAND)
        vf.append(GRADES[grade])
        if extra_vf: vf.append(extra_vf)
        vf.append("format=yuv420p")
        cmd = [FF, "-v", "error", "-ss", f"{tin:.3f}", "-t", f"{dur:.3f}", "-i", clip_path(cid),
               "-filter_complex" if is_portrait(cid) else "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"]
    p = sp.Popen(cmd, stdout=sp.PIPE, stderr=sp.DEVNULL, bufsize=0)
    fs = W * H * 3 // 2
    try:
        while True:
            buf = bytearray(fs); mv = memoryview(buf); got = 0
            while got < fs:
                r = p.stdout.readinto(mv[got:])
                if not r: break
                got += r
            if got < fs: break
            yuv = np.frombuffer(buf, np.uint8).reshape(H * 3 // 2, W)
            yield cv2.cvtColor(yuv, cv2.COLOR_YUV2RGB_I420)
    finally:
        try: p.kill()
        except Exception: pass
        p.wait()

def to_yuv(fr):
    return cv2.cvtColor(np.ascontiguousarray(fr), cv2.COLOR_RGB2YUV_I420).tobytes()

def transform(fr, z, cx, cy, rot=0.0, dx=0.0, dy=0.0):
    if abs(z - 1) < 1e-4 and abs(rot) < 1e-4 and dx == 0 and dy == 0: return fr
    z = max(z, 1.0 + abs(math.sin(math.radians(rot))) * 0.6)  # avoid black corners when rotating
    # keep crop inside frame
    hw, hh = 0.5 / z, 0.5 / z
    cx = min(max(cx, hw), 1 - hw); cy = min(max(cy, hh), 1 - hh)
    M = cv2.getRotationMatrix2D((cx * W, cy * H), rot, z)
    M[0, 2] += W / 2 - cx * W + dx; M[1, 2] += H / 2 - cy * H + dy
    return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def motion_blur(fr, amount, horizontal=True):
    small = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    k = max(3, int(amount / 4) | 1)
    ker = np.zeros((k, k), np.float32)
    if horizontal: ker[k // 2, :] = 1.0 / k
    else: ker[:, k // 2] = 1.0 / k
    small = cv2.filter2D(small, -1, ker)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)

def bg_blur(fr, dark=0.45):
    small = cv2.resize(fr, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 6)
    out = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) * dark
    return out.astype(np.uint8)

def vignette_mask():
    y, x = np.ogrid[:H, :W]
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    return np.clip(1 - 0.22 * np.clip(d - 0.55, 0, None) ** 1.5, 0, 1).astype(np.float32)[..., None]
VIG = None

# ----------------------------------------------------------------- audio
def extract_audio(cid, tin, dur, speed=1.0, clean=True):
    af = ["highpass=f=85", "lowpass=f=12000"]
    if clean: af += ["afftdn=nf=-28:nr=10", "acompressor=threshold=-22dB:ratio=3:attack=8:release=120:makeup=3"]
    if speed != 1.0:
        # pitch-preserving tempo change (only used for mild changes)
        s = speed; chain = []
        while s > 2.0: chain.append("atempo=2.0"); s /= 2
        while s < 0.5: chain.append("atempo=0.5"); s /= 0.5
        chain.append(f"atempo={s:.4f}"); af += chain
    cmd = [FF, "-v", "error", "-ss", f"{tin:.3f}", "-t", f"{dur:.3f}", "-i", clip_path(cid), "-vn",
           "-af", ",".join(af), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    raw = sp.run(cmd, stdout=sp.PIPE).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).T.copy()

def load_wav(path):
    sr, x = wavfile.read(path)
    x = x.astype(np.float32) / (32768.0 if x.dtype == np.int16 else 1.0)
    if x.ndim == 1: x = np.stack([x, x], 1)
    return x.T.copy()

BPM_OF = {}
def loop_ext(m, need, fname):
    """Extend a music track past its end by repeating whole bars (keeps beat phase), keeping the original outro."""
    import re
    mt = re.search(r"_(\d{2,3})\.wav$", fname)
    bpm = BPM_OF.get(fname) or (int(mt.group(1)) if mt else 100)
    bar = int(round(4 * 60.0 / bpm * SR))
    n = m.shape[1]
    tail = min(4 * bar, n // 4)
    P = n - tail
    back = 16 * bar
    while back > P // 2 and back > bar: back //= 2
    xf = int(0.08 * SR)
    out = m[:, :P].copy()
    loop = m[:, P - back:P]
    ramp = np.linspace(0, 1, xf, dtype=np.float32)
    while out.shape[1] + tail < need:
        seg = loop.copy()
        out[:, -xf:] = out[:, -xf:] * (1 - ramp) + m[:, P - back - xf:P - back] * ramp
        out = np.concatenate([out, seg], 1)
    return np.concatenate([out, m[:, P:]], 1)

def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)

def speech_norm(x, target=-20.0, max_gain=14.0):
    """Normalise a dialogue chunk by the loudness of its active (speech) parts."""
    if x.shape[1] < 100: return x
    mono = x.mean(0)
    win = int(0.05 * SR)
    frames = mono[: len(mono) // win * win].reshape(-1, win)
    e = 20 * np.log10(np.sqrt((frames ** 2).mean(1)) + 1e-9)
    if len(e) == 0: return x
    thr = np.percentile(e, 70)
    act = e[e >= thr - 6]
    lvl = 10 * np.log10(np.mean(10 ** (act / 10))) if len(act) else -40
    g = np.clip(target - lvl, -12, max_gain)
    return x * (10 ** (g / 20))

# ----------------------------------------------------------------- render
class Timeline:
    def __init__(self, shots, out_video, out_audio_dir, music_cues=(), sfx=(), dialogue_gain=1.0, master_lufs=-14):
        self.shots = shots; self.out_video = out_video; self.out_audio_dir = out_audio_dir
        self.music_cues = music_cues; self.sfx = sfx

    def layout(self):
        """Compute start time of each shot on the output timeline (accounting for crossfades)."""
        t = 0.0; lay = []
        for i, s in enumerate(self.shots):
            d = s.out_dur()
            ov = s.xfade if (i > 0 and s.xfade) else 0.0
            t -= ov
            lay.append((t, d)); t += d
        self.total = t
        return lay

    def render_video(self, crf=12, preset="veryfast"):
        lay = self.layout()
        enc = sp.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", str(FPS),
                        "-i", "-", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
                        "-g", "50", self.out_video], stdin=sp.PIPE)
        pending = []  # frames held back for crossfade with the next shot
        written = 0
        for i, s_ in enumerate(self.shots):
            nxt = self.shots[i + 1] if i + 1 < len(self.shots) else None
            hold = int(round(nxt.xfade * FPS)) if (nxt is not None and nxt.xfade) else 0
            n = int(round(s_.out_dur() * FPS))
            prev = pending; pending = []
            k = len(prev)
            for j, fr in enumerate(s_.frames()):
                if j < k:
                    a = (j + 1) / (k + 1)
                    fr = cv2.addWeighted(prev[j], 1 - a, fr, a, 0)
                if hold and j >= n - hold:
                    pending.append(fr.copy()); continue
                enc.stdin.write(to_yuv(fr)); written += 1
            print(f"  shot {i+1}/{len(self.shots)} {s_.label} -> {n} frames (t={lay[i][0]:.2f})", flush=True)
        for f in pending:
            enc.stdin.write(to_yuv(f)); written += 1
        enc.stdin.close(); enc.wait()
        print("video frames written:", written, "=", written / FPS, "s", flush=True)
        return written

    def render_audio(self, total_frames):
        lay = self.layout()
        N = int(total_frames / FPS * SR) + SR
        dia = np.zeros((2, N), np.float32)
        nat = np.zeros((2, N), np.float32)
        speech_mask = np.zeros(N, np.float32)
        for (t0, d), s in zip(lay, self.shots):
            if s.audio == "mute": continue
            a = s.audio_samples()
            if a is None: continue
            st = int(t0 * SR)
            L = min(a.shape[1], N - st, int(d * SR))
            a = a[:, :L].copy()
            tgt = s.norm if s.norm is not None else (-19.0 if s.audio_kind == "dialogue" else -27.0)
            if tgt != "raw": a = speech_norm(a, tgt)
            # short fades to avoid clicks; longer if crossfade
            fi = int(max(0.012, s.xfade or 0) * SR); fo = int(0.015 * SR)
            if L > fi + fo:
                a[:, :fi] *= np.linspace(0, 1, fi); a[:, L - fo:] *= np.linspace(1, 0, fo)
            target = dia if s.audio_kind == "dialogue" else nat
            target[:, st:st + L] += a * s.gain
            if s.audio_kind == "dialogue" and s.duck:
                speech_mask[st:st + L] = np.maximum(speech_mask[st:st + L], 1.0)
        # music bed
        mus = np.zeros((2, N), np.float32)
        for c in self.music_cues:
            m = load_wav(os.path.join(MUSIC, c["file"]))
            src0 = int(c.get("src", 0.0) * SR)
            st = int(c["at"] * SR); L = int(c["dur"] * SR)
            if src0 + L > m.shape[1]:
                m = loop_ext(m, src0 + L, c["file"])
            seg = m[:, src0:src0 + L]
            L = min(seg.shape[1], N - st)
            seg = seg[:, :L].copy() * (10 ** (c.get("db", 0) / 20))
            fi = int(c.get("fade_in", 0.05) * SR); fo = int(c.get("fade_out", 0.6) * SR)
            if fi: seg[:, :fi] *= np.linspace(0, 1, fi) ** 2
            if fo and L > fo: seg[:, L - fo:] *= np.linspace(1, 0, fo) ** 2
            mus[:, st:st + L] += seg
        # ducking envelope: smooth attack/release around speech
        win = int(0.02 * SR)
        sm = speech_mask[: N // win * win].reshape(-1, win).max(1)
        att, rel = 0.10, 0.45
        env = np.zeros_like(sm); v = 0.0
        # look-ahead so music dips slightly before speech
        la = int(0.15 / 0.02)
        sm = np.concatenate([sm[la:], np.zeros(la)])
        for i, x in enumerate(sm):
            coef = 0.02 / att if x > v else 0.02 / rel
            v = v + (x - v) * min(1, coef)
            env[i] = v
        env = np.repeat(env, win); env = np.concatenate([env, np.zeros(N - len(env))])
        duck_db = -13.0
        mus *= 10 ** ((duck_db * env) / 20)
        # sfx
        fx = np.zeros((2, N), np.float32)
        for e in self.sfx:
            x = load_wav(os.path.join(MUSIC, e["file"])) * (10 ** (e.get("db", 0) / 20))
            st = int(e["at"] * SR); L = min(x.shape[1], N - st)
            if L > 0: fx[:, st:st + L] += x[:, :L]
        mix = dia + nat + mus + fx
        mix = mix[:, : int(total_frames / FPS * SR)]
        stems = dict(dialogue=dia, nat=nat, music=mus, sfx=fx)
        return mix, stems

class Shot:
    def __init__(self, cid, tin, tout, label="", speed=1.0, grade="day", kfs=None, rot=0.0, flip=False,
                 audio="src", audio_kind="dialogue", gain=1.0, duck=True, xfade=0.0, flash_in=False, whip_in=False,
                 whip_out=False, freeze=0.0, freeze_style=None, shake=None, audio_src=None, bw=False,
                 vig=True, extra_vf=None, fade_in=0.0, fade_out=0.0, clean=True, freeze_audio=True,
                 ev=None, sfx=None, flashes=None, norm=None):
        self.cid, self.tin, self.tout, self.label = cid, tin, tout, label
        self.speed, self.grade = speed, grade
        self.kfs = kfs or [(0, 1.0, 0.5, 0.5)]
        self.rot, self.flip = rot, flip
        self.audio, self.audio_kind, self.gain, self.duck = audio, audio_kind, gain, duck
        self.xfade, self.flash_in, self.whip_in, self.whip_out = xfade, flash_in, whip_in, whip_out
        self.freeze, self.freeze_style, self.shake = freeze, freeze_style, shake
        self.audio_src = audio_src  # (cid, tin) to take audio from elsewhere
        self.bw, self.vig, self.extra_vf = bw, vig, extra_vf
        self.fade_in, self.fade_out, self.clean = fade_in, fade_out, clean
        self.freeze_audio = freeze_audio
        self.ev = ev or []; self.sfx = sfx or []; self.flashes = flashes or []
        self.norm = norm

    def src_dur(self): return self.tout - self.tin
    def move_dur(self): return self.src_dur() / self.speed
    def out_dur(self):
        return round((self.move_dur() + self.freeze) * FPS) / FPS

    def frames(self):
        """Generator of processed frames (streaming, constant memory)."""
        n_move = int(round(self.move_dur() * FPS))
        n_tot = int(round(self.out_dur() * FPS))
        gen = decode(self.cid, self.tin, self.src_dur() + 0.2, self.speed, self.grade, self.extra_vf)
        last = None
        for k in range(n_tot):
            if k < n_move:
                try: last = next(gen)
                except StopIteration:
                    if last is None: raise RuntimeError(f"no frames for {self.label}")
            fr = last
            yield self.process(fr, k, n_move, n_tot)
        gen.close()

    def process(self, fr, k, n_move, n_tot):
        t = k / FPS
        if self.flip: fr = fr[::-1, ::-1]
        z = kf_value(self.kfs, t, 1); cx = kf_value(self.kfs, t, 2); cy = kf_value(self.kfs, t, 3)
        dx = dy = 0.0
        if self.shake:
            st, amp, dd = self.shake
            if st <= t < st + dd:
                p = 1 - (t - st) / dd
                dx = amp * p * math.sin(t * 90); dy = amp * p * math.cos(t * 73)
                z = max(z, 1 + amp / 400)
        fr = transform(fr, z, cx, cy, self.rot, dx, dy)
        if k >= n_move and self.freeze_style:
            if self.freeze_style == "blur": fr = bg_blur(fr, 0.5)
            elif self.freeze_style == "dark": fr = (fr.astype(np.float32) * 0.55).astype(np.uint8)
            elif self.freeze_style == "bw":
                g = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY); fr = np.stack([g] * 3, -1)
        if self.bw:
            g = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY); fr = np.stack([g] * 3, -1)
        if self.whip_in and k < 5:
            fr = motion_blur(fr, (5 - k) * 70)
        if self.whip_out and k >= n_tot - 5:
            fr = motion_blur(fr, (k - (n_tot - 6)) * 70)
        if self.flash_in and k < 5:
            a = 1 - k / 5
            fr = cv2.addWeighted(fr, 1 - a, np.full_like(fr, 255), a, 0)
        for ft in self.flashes:
            fk = int(round(ft * FPS))
            if fk <= k < fk + 4:
                a = 0.85 * (1 - (k - fk) / 4)
                fr = cv2.addWeighted(fr, 1 - a, np.full_like(fr, 255), a, 0)
        od = n_tot / FPS
        if self.fade_in and t < self.fade_in:
            fr = (fr.astype(np.float32) * (t / self.fade_in)).astype(np.uint8)
        if self.fade_out and t > od - self.fade_out:
            fr = (fr.astype(np.float32) * max(0, (od - t) / self.fade_out)).astype(np.uint8)
        return fr

    def audio_samples(self):
        if is_still(self.cid) or self.cid.startswith("Q:"): return None
        if self.audio_src:
            cid, tin = self.audio_src
            return extract_audio(cid, tin, self.out_dur(), 1.0, self.clean)
        if self.speed != 1.0 and not (0.5 <= self.speed <= 2.0):
            return None
        dur = self.src_dur()
        a = extract_audio(self.cid, self.tin, dur, self.speed, self.clean)
        if self.freeze and self.freeze_audio:
            # let the real audio continue under the freeze frame
            more = extract_audio(self.cid, self.tout, self.freeze, 1.0, self.clean)
            a = np.concatenate([a, more], 1)
        return a

def write_master(video_path, audio_mix, out_path, ass_path=None, crf=18, preset="medium", lufs=-14.0):
    tmpwav = out_path + ".mix.wav"
    a = np.clip(audio_mix, -1, 1)
    wavfile.write(tmpwav, SR, (a.T * 32767).astype(np.int16))
    vf = "vignette=angle=0.36:mode=forward:eval=init"
    if ass_path:
        ap = ass_path.replace("\\", "/").replace(":", "\\:")
        fd = FONTS.replace("\\", "/").replace(":", "\\:")
        vf += f",subtitles='{ap}':fontsdir='{fd}'"
    # measure loudness first (two-pass loudnorm for accuracy)
    meas = sp.run([FF, "-hide_banner", "-i", tmpwav, "-af", f"loudnorm=I={lufs}:TP=-1.0:LRA=11:print_format=json", "-f", "null", "-"],
                  stderr=sp.PIPE, text=True, encoding="utf-8", errors="ignore").stderr
    js = json.loads(meas[meas.rfind("{"): meas.rfind("}") + 1])
    ln = (f"loudnorm=I={lufs}:TP=-1.0:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
          f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true")
    cmd = [FF, "-v", "error", "-y", "-i", video_path, "-i", tmpwav, "-vf", vf, "-af", ln + ",aresample=48000",
           "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-r", str(FPS), "-g", "50", "-bf", "2", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
           "-movflags", "+faststart", "-shortest", out_path]
    sp.run(cmd, check=True)
    os.remove(tmpwav)
