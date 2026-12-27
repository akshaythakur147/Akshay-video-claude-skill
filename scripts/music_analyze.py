import librosa, numpy as np, glob, os, json, sys
M = os.path.join(os.environ["VLOG_SRC"], os.environ.get("VLOG_OUT", "YouTube_Vlog_Final"), "03_Project_Assets", "music")
out = {}
for f in sorted(glob.glob(os.path.join(M, "*.mp3"))):
    y, sr = librosa.load(f, sr=22050, mono=True)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    rms = librosa.feature.rms(y=y, hop_length=sr // 2)[0]           # 0.5 s resolution
    db = 20 * np.log10(rms + 1e-6); db -= db.max()
    # energy per 4 s block
    blocks = [round(float(np.mean(db[i:i + 8])), 1) for i in range(0, len(db), 8)]
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    name = os.path.basename(f)
    out[name] = dict(dur=round(len(y) / sr, 2), bpm=round(float(np.atleast_1d(tempo)[0]), 1),
                     beats=[round(float(b), 3) for b in beats], energy4s=blocks)
    print(f"{name[:48]:48s} {out[name]['dur']:6.1f}s {out[name]['bpm']:6.1f}bpm  E:", " ".join(f"{b:.0f}" for b in blocks), flush=True)
json.dump(out, open(os.path.join(M, "..", "..", "_work", "music_analysis.json"), "w"), indent=0)
