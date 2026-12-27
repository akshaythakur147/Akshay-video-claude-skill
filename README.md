# travel-vlog-editor — a Claude Code skill

Give Claude Code a folder of trip footage (GoPro, phone or camera videos and photos) and it plans,
scripts, edits and renders a **story-driven travel vlog** plus a **30-second trailer**.
Built for Hindi/Hinglish family trips, but works in any language. Runs on **Windows, macOS and Linux**.

- **Story over montage:** day chapters made of scenes, each with an opening, a conflict and a payoff.
- **Respects people:** no mid-sentence or mid-joke cuts, flattering frames only, your own exclusions.
- **Sound-led transitions** and a proper wind-down ending.
- **Plan first:** a day-by-day table and a scene script for you to approve before anything renders.
- **Pipeline:** date/GPS discovery, clip strips, Whisper transcription (GPU or CPU), photo de-duplication,
  an ffmpeg + OpenCV + numpy render engine, resumable renders, automated quality checks.

## Install (2 minutes)
```bash
git clone https://github.com/akshaythakur147/Akshay-video-claude-skill ~/.claude/skills/travel-vlog-editor
cd ~/.claude/skills/travel-vlog-editor
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/setup_check.py                          # tells you what else to install
```
You also need **ffmpeg** (full build) and, recommended, **ExifTool**:

| OS | ffmpeg | ExifTool |
|---|---|---|
| Windows | `winget install Gyan.FFmpeg` | `winget install OliverBetz.ExifTool` |
| macOS | `brew install ffmpeg` | `brew install exiftool` |
| Linux | `sudo apt install ffmpeg` | `sudo apt install libimage-exiftool-perl` |

An NVIDIA GPU makes transcription much faster, but is not required.

## Use
Open Claude Code and say something like:

> Make a vlog from `D:\Trips\Goa2024`. We speak Hindi. Keep it under 20 minutes, no alcohol shots.

Claude checks your setup, shows you the dates and places it found, writes a scene-by-scene script for
you to approve, then renders everything into `<your folder>/YouTube_Vlog_Final/`.
Your original files are never modified.

## Settings (environment variables)
| Variable | Meaning |
|---|---|
| `VLOG_SRC` | footage folder (required) |
| `VLOG_LANG` | spoken language for transcription, e.g. `hi`, `en`, `ta` (default `hi`) |
| `VLOG_OUT` | output folder name (default `YouTube_Vlog_Final`) |
| `FFMPEG`, `FFPROBE`, `EXIFTOOL` | tool paths if they are not on PATH |
| `WHISPER_MODEL` | `large-v3-turbo` (default) or `small` for slow CPUs |
| `VLOG_EXCLUDE` | comma-separated file names (without extension) to skip |
| `VLOG_DATES` | only use photos from these dates, e.g. `2024:12` |

## Music
Use music you have a licence for. The skill defaults to Pixabay Music and writes a credits file;
some Pixabay tracks can still trigger a YouTube Content ID claim (not a strike).

## Licence
MIT for the code. Fonts downloaded by `install_fonts.py` are under the SIL Open Font License.
