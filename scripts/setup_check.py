"""Check that this computer has everything the skill needs, and print how to install what is missing.
Run: python setup_check.py"""
import shutil, subprocess as sp, sys, os, platform, importlib.util
OS = platform.system()
ok = True
def say(good, what, fix=""):
    global ok
    print(("  [ok]   " if good else "  [MISSING] ") + what + ("" if good else f"\n          -> {fix}"))
    ok &= good
print(f"System: {OS} {platform.release()}, Python {sys.version.split()[0]}, {os.cpu_count()} CPU threads")
say(sys.version_info >= (3, 9), "Python 3.9+", "install Python 3.11 from python.org")
inst = {"Windows": "winget install Gyan.FFmpeg", "Darwin": "brew install ffmpeg", "Linux": "sudo apt install ffmpeg"}[OS] if OS in ("Windows", "Darwin", "Linux") else "install ffmpeg"
ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
say(bool(ff), "ffmpeg", inst + "   (or set FFMPEG=/path/to/ffmpeg)")
if ff:
    out = sp.run([ff, "-hide_banner", "-buildconf"], capture_output=True, text=True).stdout
    for lib in ("libass", "libx264", "libzimg"):
        say(lib in out, f"ffmpeg built with {lib}", "use a 'full' ffmpeg build (gyan.dev full on Windows, Homebrew ffmpeg on macOS)")
say(bool(shutil.which("ffprobe") or os.environ.get("FFPROBE")), "ffprobe", "comes with ffmpeg; set FFPROBE if not on PATH")
ex = {"Windows": "winget install OliverBetz.ExifTool", "Darwin": "brew install exiftool", "Linux": "sudo apt install libimage-exiftool-perl"}.get(OS, "install ExifTool")
say(bool(shutil.which("exiftool") or os.environ.get("EXIFTOOL")), "ExifTool (recommended: accurate dates/GPS)", ex)
pk = {"faster_whisper": "faster-whisper", "numpy": "numpy", "scipy": "scipy", "cv2": "opencv-python", "PIL": "pillow",
      "pillow_heif": "pillow-heif", "librosa": "librosa", "reverse_geocoder": "reverse_geocoder"}
miss = [p for m, p in pk.items() if importlib.util.find_spec(m) is None]
say(not miss, "Python packages", "pip install -r requirements.txt   (missing: " + ", ".join(miss) + ")")
gpu = bool(shutil.which("nvidia-smi"))
print(f"  [info] NVIDIA GPU: {'yes - fast transcription' if gpu else 'no - transcription runs on CPU (slower; set WHISPER_MODEL=small to speed up)'}")
try:
    import shutil as sh; free = sh.disk_usage(os.environ.get("VLOG_SRC", ".")).free / 1e9
    print(f"  [info] free disk: {free:.0f} GB (need roughly 2x the footage size for temporary files)")
except Exception: pass
print("\nREADY" if ok else "\nFix the MISSING items above, then run this again.")
