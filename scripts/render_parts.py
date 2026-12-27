"""Detached render: trailer first (skipped if done), then the film in resumable chunks, then join + audio + titles."""
import sys, os, subprocess as sp, time
which = sys.argv[1] if len(sys.argv) > 1 else "both"
sys.argv = [sys.argv[0], "render"]
sys.path.insert(0, os.path.dirname(__file__))
import engine as E
import build as B  # your project's edit decision list
NPARTS = 4
ORIG = E.Timeline.render_video

def chunked(self, crf=12, preset="veryfast"):
    shots = self.shots; lay = self.layout()
    cuts = [0]
    for p in range(1, NPARTS):
        target = self.total * p / NPARTS
        cuts.append(min(range(1, len(shots)), key=lambda i: abs(lay[i][0] - target)))
    cuts.append(len(shots))
    parts = []
    for p in range(NPARTS):
        sub = shots[cuts[p]:cuts[p + 1]]
        out = self.out_video.replace(".mp4", f"_part{p + 1}.mp4"); done = out + ".done"; parts.append(out)
        if os.path.exists(done) and os.path.exists(out):
            print(f"part {p + 1}/{NPARTS}: already rendered, skipping", flush=True); continue
        print(f"part {p + 1}/{NPARTS}: shots {cuts[p] + 1}-{cuts[p + 1]} ...", flush=True)
        n = ORIG(E.Timeline(sub, out, E.WORK), crf, preset)
        open(done, "w").write(str(n)); print(f"part {p + 1} done: {n} frames", flush=True)
    lst = self.out_video + ".txt"
    with open(lst, "w") as f:
        for p in parts: f.write("file '" + p.replace("\\", "/") + "'\n")
    sp.run([E.FF, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", self.out_video], check=True)
    n = sum(int(open(p + ".done").read()) for p in parts)
    print(f"joined {n} frames (timeline expects {int(round(self.total * E.FPS))})", flush=True)
    return n

if which in ("both", "trailer") and not os.path.exists(B.TRAILER_OUT):
    B._LBL.clear(); sh, mu = B.trailer(); B.build(sh, mu, "trailer", B.TRAILER_OUT)
if which in ("both", "film"):
    E.Timeline.render_video = chunked; B.Timeline = E.Timeline
    B._LBL.clear(); sh, mu = B.film(); B.build(sh, mu, "film", B.FILM_OUT)
print("ALL DONE", time.strftime("%H:%M"), flush=True)
