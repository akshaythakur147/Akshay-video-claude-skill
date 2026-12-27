"""Transcribe every video in VLOG_SRC with faster-whisper (word timestamps).
GPU (CUDA) if available, otherwise CPU. Output: <_work>/transcripts/<stem>.json and <_work>/dialogue.txt.
Env: VLOG_SRC (required), VLOG_LANG (default hi), WHISPER_MODEL (default large-v3-turbo; use 'small' on slow CPUs)."""
import os, sys, json, time, glob, shutil, subprocess as sp
if os.name == "nt":  # pip-installed CUDA libs (nvidia-cublas-cu12 / nvidia-cudnn-cu12) on Windows
    base = os.path.join(os.path.dirname(sys.executable), "..", "Lib", "site-packages", "nvidia")
    for d in ("cublas", "cudnn", "cuda_nvrtc"):
        p = os.path.abspath(os.path.join(base, d, "bin"))
        if os.path.isdir(p): os.add_dll_directory(p); os.environ["PATH"] = p + os.pathsep + os.environ["PATH"]
FF = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
D = os.environ["VLOG_SRC"]; W = os.path.join(D, os.environ.get("VLOG_OUT", "YouTube_Vlog_Final"), "_work")
LANG = os.environ.get("VLOG_LANG", "hi"); MODEL = os.environ.get("WHISPER_MODEL", "large-v3-turbo")
EXT = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mts")
for d in ("audio16", "transcripts"): os.makedirs(os.path.join(W, d), exist_ok=True)
clips = sorted(f for f in os.listdir(D) if f.lower().endswith(EXT) and not f.startswith("."))
excl = set(x.strip().upper() for x in os.environ.get("VLOG_EXCLUDE", "").split(",") if x.strip())
clips = [f for f in clips if os.path.splitext(f)[0].upper() not in excl]
t0 = time.time()
for f in clips:
    o = os.path.join(W, "audio16", os.path.splitext(f)[0] + ".wav")
    if not os.path.exists(o):
        sp.run([FF, "-v", "error", "-y", "-i", os.path.join(D, f), "-vn", "-ac", "1", "-ar", "16000", o])
print("audio extracted", len(clips), round(time.time() - t0), "s", flush=True)
from faster_whisper import WhisperModel
try:
    m = WhisperModel(MODEL, device="cuda", compute_type="int8_float32"); print("using GPU", flush=True)
except Exception as e:
    print("no usable GPU (", str(e)[:80], ") -> CPU; this is slower", flush=True)
    m = WhisperModel(MODEL, device="cpu", compute_type="int8")
lines = []
for i, f in enumerate(clips):
    stem = os.path.splitext(f)[0]
    a = os.path.join(W, "audio16", stem + ".wav"); op = os.path.join(W, "transcripts", stem + ".json")
    if not os.path.exists(op) and os.path.exists(a) and os.path.getsize(a) > 2000:
        segs, info = m.transcribe(a, language=LANG, beam_size=5, word_timestamps=True, temperature=[0.0, 0.2, 0.4],
            compression_ratio_threshold=2.2, log_prob_threshold=-1.0, no_speech_threshold=0.5, vad_filter=True,
            vad_parameters=dict(threshold=0.5, min_silence_duration_ms=400, speech_pad_ms=250),
            repetition_penalty=1.15, no_repeat_ngram_size=4, hallucination_silence_threshold=1.5, condition_on_previous_text=False)
        out = [dict(start=round(s.start, 2), end=round(s.end, 2), text=s.text.strip(), lp=round(s.avg_logprob, 2), ns=round(s.no_speech_prob, 2),
                    words=[dict(w=w.word, s=round(w.start, 2), e=round(w.end, 2), p=round(w.probability, 2)) for w in (s.words or [])]) for s in segs]
        json.dump(out, open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    if os.path.exists(op):
        segs = json.load(open(op, encoding="utf-8"))
        if segs:
            lines.append(f"## {stem}")
            lines += [f"  {s['start']:6.1f}-{s['end']:6.1f} {s['text']}" for s in segs]
    if i % 20 == 0: print("transcribed", i + 1, "/", len(clips), round(time.time() - t0), "s", flush=True)
open(os.path.join(W, "dialogue.txt"), "w", encoding="utf-8").write("\n".join(lines))
print("ALL DONE", round(time.time() - t0), "s", flush=True)
