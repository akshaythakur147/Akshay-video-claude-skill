import subprocess as sp, json, os, re, sys, datetime
FF = os.environ.get("FFMPEG") or __import__("shutil").which("ffmpeg") or "ffmpeg"  # set FFMPEG if not on PATH
D = os.environ["VLOG_SRC"]
rows = json.load(open(sys.argv[1]))
out = {}
for r in rows:
    f = os.path.join(D, r["f"])
    raw = sp.run([FF, "-v", "error", "-i", f, "-map", "0:d:0?", "-c", "copy", "-f", "rawvideo", "-"], capture_output=True).stdout
    g = [raw[m.start()+8:m.start()+24].decode("ascii", "ignore") for m in re.finditer(b"GPSU", raw)]
    fx = [int.from_bytes(raw[m.start()+8:m.start()+12], "big") for m in re.finditer(b"GPSF", raw)]
    lat = None
    good = [x for x, k in zip(g, fx) if k >= 2] if fx else []
    mt = datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime("%Y-%m-%d %H:%M")
    out[r["f"]] = dict(ct=r["ct"], gps_first=g[0] if g else None, gps_fix=(good[0] if good else None), nfix=sum(1 for k in fx if k >= 2), mtime=mt)
json.dump(out, open(sys.argv[2], "w"), indent=0)
