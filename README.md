# travel-vlog-editor — a Claude Code skill

Turns a folder of personal trip footage (GoPro / iPhone videos, photos, Live Photos) into a
story-driven travel vlog with a 30-second trailer — built for Hindi-speaking family trips.

- **Story over montage:** day chapters made of scenes, each with an opening, a conflict and a payoff.
- **Respects people:** no mid-sentence or mid-joke cuts, flattering frames only, configurable exclusions.
- **Sound-led transitions** and a proper wind-down ending.
- **Hinglish on-screen text**, modern royalty-free music with credits, −14 LUFS master.
- **Pipeline:** metadata/GPS dating, contact sheets, Whisper transcription, photo de-duplication,
  an ffmpeg + OpenCV + numpy render engine, resumable chunked renders, automated QC.

## Install
Copy this folder to `~/.claude/skills/travel-vlog-editor/`. Claude Code picks it up automatically.

## Requirements
ffmpeg (with libass, libx264), ExifTool, Python 3.11 with `faster-whisper numpy scipy opencv-python
pillow pillow-heif librosa reverse_geocoder` (a CUDA GPU speeds up transcription).

## Configuration (environment variables)
| Variable | Meaning |
|---|---|
| `VLOG_SRC` | footage folder (output goes to `VLOG_SRC/YouTube_Vlog_Final/`) |
| `FFMPEG` | path to ffmpeg if it is not on PATH |
| `VLOG_EXCLUDE` | comma-separated file stems to skip |
| `VLOG_STILLS` | JSON listing photos/pairs/burst flip-books to prepare |
| `VLOG_FILM`, `VLOG_TRAILER` | output file names checked by `qc.py` |

`render_parts.py` and `storyboard_sheet.py` import a per-project `build.py` (your edit decision list).
