"""Edit decision list TEMPLATE - copy to build.py (same folder) and fill in for your project.
Run:  python build.py plan      -> checks clip ranges, writes _work/{trailer,film}_edl.json (fast, no render)
      python render_parts.py    -> renders trailer then film (resumable chunks), adds audio + titles
Clip ids are file stems from meta.json (e.g. "GH011316", "IMG_1234" or iPhone shorthand "1234").
Photos: "S:<name>" = still prepared by prep_stills.py, "Q:<name>" = flip-book mp4."""
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
import engine as E
from engine import Shot, Timeline, write_master

TITLE = os.environ.get("VLOG_TITLE", "My Trip")
TRAILER_OUT = os.path.join(E.ROOT, "01_Trailer", "Trailer_30sec.mp4")
FILM_OUT = os.path.join(E.ROOT, "02_Full_Vlog", "Vlog.mp4")
_LBL = []   # labels used (render_parts clears it before each build)

def V(cid, tin, tout, label="", **kw):
    """Video shot. kw: speed, grade ('day','shade','warm','dusk','night'...), audio_kind ('dialogue' or 'nat'),
    xfade (crossfade seconds from previous shot), fade_in/fade_out, gain, duck."""
    _LBL.append(label or cid); return Shot(cid, tin, tout, label=label or cid, **kw)

def P(name, dur, label="", **kw):
    """Photo shot (prepared still), gentle 1.00 -> 1.05 push-in."""
    kw.setdefault("kfs", [(0, 1.0, 0.5, 0.5), (dur, 1.05, 0.5, 0.5)]); kw.setdefault("audio", "mute")
    _LBL.append(label or name); return Shot("S:" + name, 0, dur, label=label or name, grade="none", **kw)

# music cue: {"file": "track.wav" in 03_Project_Assets/music, "at": start s, "dur": s, "src": offset in track, "db": gain,
#             "fade_in": s, "fade_out": s}
# titles:   (start, end, ASS style, text)   styles defined in ASS_HEADER below; text in Hinglish

def trailer():
    shots = [
        # V("GH011316", 12.0, 15.5, "hook - best line", audio_kind="dialogue"),
        # P("pool_wide", 2.0, "pool"),
    ]
    music = [
        # dict(file="upbeat.wav", at=0, dur=30, src=0, fade_out=1.0),
    ]
    return shots, music

def film():
    t_shots, t_music = trailer()
    shots = list(t_shots)
    shots += [
        # --- Chapter 1: opening (establishing) -> middle (conflict / dialogue) -> ending (payoff)
        # V("GH011320", 0.0, 6.0, "ch1 establishing", audio_kind="nat", xfade=1.0),
        # V("GH011321", 3.2, 14.8, "ch1 dialogue setup", audio_kind="dialogue"),
        # V("GH011322", 0.0, 5.0, "ch1 payoff", fade_out=1.0),
    ]
    music = list(t_music) + [
        # dict(file="calm.wav", at=31, dur=120, src=0, fade_in=1.5, fade_out=3.0),
    ]
    return shots, music

TITLES = {
    "trailer": [
        # (27.0, 30.0, "Title", TITLE),
    ],
    "film": [
        # (31.0, 35.0, "Chapter", "Day 1 · Kuta"),
        # (40.0, 43.0, "Caption", "2 HOURS LATER..."),
    ],
}

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,Anton,150,&H00FFFFFF,&H0,&H00000000,&H64000000,0,0,0,0,100,100,2,0,1,3,4,5,60,60,60,1
Style: Chapter,Anton,110,&H00FFFFFF,&H0,&H00000000,&H64000000,0,0,0,0,100,100,2,0,1,3,4,5,60,60,60,1
Style: Caption,Poppins,64,&H00FFFFFF,&H0,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,3,2,2,80,80,90,1
Style: Place,Poppins,38,&H00FFFFFF,&H0,&H00000000,&H64000000,1,0,0,0,100,100,3,0,1,2,2,1,70,70,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

def _ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def write_ass(name):
    path = os.path.join(E.ROOT, "03_Project_Assets", "graphics", f"{name}_titles.ass")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ev = "".join(f"Dialogue: 0,{_ts(a)},{_ts(b)},{st},,0,0,0,,{{\\fad(400,400)}}{txt}\n" for a, b, st, txt in TITLES[name])
    open(path, "w", encoding="utf-8").write(ASS_HEADER + ev)
    return path

def build(shots, music, name, out_path):
    for s in shots:   # sanity: ranges inside the clip
        if not s.cid.startswith(("S:", "Q:")):
            d = float(E.meta(s.cid).get("Duration") or 0)
            assert 0 <= s.tin < s.tout <= d + 0.05, f"{s.label}: {s.tin}-{s.tout} outside clip length {d:.2f}"
    tl = Timeline(shots, os.path.join(E.WORK, "tmp", f"{name}_video.mp4"), E.WORK, music_cues=music)
    lay = tl.layout()
    edl = dict(total=tl.total, shots=[dict(i=i, label=s.label, clip=s.cid, src_in=s.tin, src_out=s.tout, speed=s.speed,
               start=round(t, 2), dur=round(d, 2)) for i, ((t, d), s) in enumerate(zip(lay, shots))], music=music)
    json.dump(edl, open(os.path.join(E.WORK, f"{name}_edl.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"{name}: {len(shots)} shots, {tl.total:.2f} s", flush=True)
    if "render" not in sys.argv: return
    os.makedirs(os.path.dirname(tl.out_video), exist_ok=True); os.makedirs(os.path.dirname(out_path), exist_ok=True)
    n = tl.render_video()
    mix, _ = tl.render_audio(n)
    write_master(tl.out_video, mix, out_path, write_ass(name))
    print("DONE", out_path, flush=True)

if __name__ == "__main__":
    _LBL.clear(); sh, mu = trailer(); build(sh, mu, "trailer", TRAILER_OUT)
    _LBL.clear(); sh, mu = film(); build(sh, mu, "film", FILM_OUT)
