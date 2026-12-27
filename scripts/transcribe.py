import os, sys, json, time, glob, subprocess as sp
sp_dir = os.path.join(os.path.dirname(sys.executable), "..", "Lib", "site-packages", "nvidia")
for d in ["cublas", "cudnn", "cuda_nvrtc"]:
    p = os.path.abspath(os.path.join(sp_dir, d, "bin"))
    if os.path.isdir(p): os.add_dll_directory(p); os.environ["PATH"] = p + os.pathsep + os.environ["PATH"]
FF = os.environ.get("FFMPEG", "ffmpeg")  # path to ffmpeg (set FFMPEG env var if not on PATH)
D = os.environ["VLOG_SRC"]; W = os.path.join(D, "YouTube_Vlog_Final", "_work")
rows = json.load(open(os.path.join(W, "meta.json"), encoding="utf-8"))
clips = [r["FileName"] for r in rows if r["FileName"].upper().endswith(".MOV") and str(r.get("t","")).startswith("2023:04")]
t0 = time.time()
for f in clips:
    o = os.path.join(W, "audio16", f[:-4] + ".wav")
    if not os.path.exists(o):
        sp.run([FF, "-v", "error", "-y", "-i", os.path.join(D, f), "-vn", "-ac", "1", "-ar", "16000", o])
print("audio extracted", len(clips), round(time.time() - t0), flush=True)
from faster_whisper import WhisperModel
m = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float32")
for i, f in enumerate(clips):
    a = os.path.join(W, "audio16", f[:-4] + ".wav"); op = os.path.join(W, "transcripts", f[:-4] + ".json")
    if os.path.exists(op) or not os.path.exists(a) or os.path.getsize(a) < 2000: continue
    segs, info = m.transcribe(a, language="hi", beam_size=5, word_timestamps=True, temperature=[0.0, 0.2, 0.4],
        compression_ratio_threshold=2.2, log_prob_threshold=-1.0, no_speech_threshold=0.5, vad_filter=True,
        vad_parameters=dict(threshold=0.5, min_silence_duration_ms=400, speech_pad_ms=250),
        repetition_penalty=1.15, no_repeat_ngram_size=4, hallucination_silence_threshold=1.5, condition_on_previous_text=False)
    out = [dict(start=round(s.start, 2), end=round(s.end, 2), text=s.text.strip(), lp=round(s.avg_logprob, 2), ns=round(s.no_speech_prob, 2),
                words=[dict(w=w.word, s=round(w.start, 2), e=round(w.end, 2), p=round(w.probability, 2)) for w in (s.words or [])]) for s in segs]
    json.dump(out, open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    if i % 20 == 0: print("transcribed", i, "/", len(clips), round(time.time() - t0), flush=True)
print("ALL DONE", round(time.time() - t0), flush=True)
