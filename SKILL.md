---
name: travel-vlog-editor
description: Turn a folder of personal trip footage (GoPro / phone / camera videos and photos) into a story-driven travel vlog with a 30-second trailer, on Windows, macOS or Linux. Built for Hindi/Hinglish family trips but works in any language. Use when the user asks to make, edit, re-cut or plan a vlog / trip video / trailer from a footage folder, or asks about dates and places in their footage.
---

# Travel vlog editor

Makes YouTube-style vlogs of the user's own trips. Priorities: STORY, real humour, people looking good —
not flashy edits. Defaults below come from a Hindi-speaking family; ask a new user once and adapt:
**spoken language** (transcription `VLOG_LANG`, default `hi`), **on-screen text language/script**
(default Hinglish), **what to exclude** (default: alcohol, kisses), **target length**, **subtitles yes/no**.

## First run on a new computer
1. `python scripts/setup_check.py` → install whatever it reports missing (ffmpeg full build, ExifTool,
   `pip install -r requirements.txt`). Prefer a virtual env. No GPU is fine (CPU transcription; use
   `WHISPER_MODEL=small` on slow machines).
2. Set `VLOG_SRC` to the footage folder (all scripts read it). Optional: `FFMPEG`, `FFPROBE`, `EXIFTOOL`,
   `VLOG_OUT` (output folder name), `VLOG_LANG`, `VLOG_EXCLUDE`, `VLOG_DATES`, `VLOG_STILLS`, `VLOG_TITLE`.
3. `python scripts/install_fonts.py` → open-licence fonts into the project (no system install needed).

## 0. Ground rules (non-negotiable)
- Never modify, rename, move or delete source files. All output goes in `<source>/YouTube_Vlog_Final/`.
- Never invent events, dialogue or facts. Unknown facts become `___` blanks for the user, never guesses.
- Do not render until the user approves the plan/script when they are in planning mode
  ("do not run now, we are making a plan" = STOP all running work immediately and only plan).
- Give a realistic time estimate (from the actual hardware) before heavy work.
- Personal data (GPS, faces, names, email) never goes to outside services. Reverse-geocode offline.

## 1. Content rules
- SKIP (defaults - confirm with the user): alcohol / drinks (ask if unsure, e.g. iced coffee), kisses, boarding passes,
  screenshots, strangers filling the frame, shaky/blown-out clips, true duplicates.
- People must look good: no mid-blink, mouth-open, or tight digital zooms on faces. Check every
  frame used for people visually (contact sheets).
- Dialogue: never cut mid-sentence or into a pun/joke. Snap cuts to word gaps (quietest 40 ms
  within ±0.35 s using 16 kHz audio + word timestamps). Mute background speech that would be cut off.
- Respect per-project exclusions the user gives (e.g. "no files from 10 Aug 2022", "no subtitles").

## 2. Story, not montage  (most important lesson)
A beat-cut highlight reel of 3-second shots felt like "a collection of videos". Instead:
- Build SCENES (one place / one event), grouped into day chapters in chronological order.
- Every scene: **Opening** (establishing shot + place/time text) → **Middle / conflict**
  (real dialogue, a wait, a challenge, a doubt, a joke setup) → **Ending / payoff** (the view,
  the photo, the reaction, music resolving).
- Without voice-over, carry the story with: real lines, on-screen text
  (e.g. "2 HOURS LATER..."), time jumps, setup → payoff cuts. Scenes with no talk are
  "experience" scenes — give them a clear start/end but never fake a conflict.
- Offer an optional user-recorded voice-over: give `[VO]` prompts with `___` blanks.
- Shots last as long as the moment needs (5–15 s+). Beat-cut only for short montages/travel bits.
- Real sound leads (voices, market noise, waves, engines); music is a bed and can drop out.
- Length = what the story needs (ask the user's maximum; ~20-30 min is fine for a week-long trip); never pad.
- Keep complete scenes the user cares about (e.g. a whole shopping scene), not one shot of it.
- Jokes come after the hook, never as the first thing.

## 3. Transitions and ending
- No abrupt jumps: J-cuts / L-cuts (next scene's sound starts early, or last scene's sound
  carries over), establishing shots for every new place, music crossfades between moods.
- Fade to black only between days, followed by a calm "Day N · Place" card.
- Ending = 60–90 s wind-down: last sunset/evening → journey home → slow recap of best moments →
  music reaches its real ending → closing title → gentle fade. Never a quick title + cut.

## 4. Trailer
- Up to ~30 s (10 s was too short to keep lines whole). Complete lines only, flattering frames only,
  best visuals, don't reveal everything. The full film opens with the same trailer.

## 5. Text, fonts, language
- Keep the speakers' language; never translate their speech. Default on-screen text for Hindi
  speakers is **Hinglish** (Hindi in English letters): "Woh ladki jo sabse alag hai... woh sabse
  chidchidi hai 😄" — use the user's choice instead if they prefer native script or English.
- Fonts (`scripts/install_fonts.py`, all OFL, read by libass from `03_Project_Assets/graphics/fonts`):
  Latin titles Anton / Poppins / Playfair; Devanagari: Mukta ExtraBold (captions), Khand Bold (titles),
  Yatra One (funny pop-ups), Kalam (handwritten), Rozha One, Tiro Devanagari Hindi, Amita.
  Never rely on whatever system font happens to be installed.
- Burn text with ASS via libass (correct shaping). Keep text off faces.

## 6. Music
- Modern music only - avoid overused, dated stock tracks.
  Self-synthesised tracks sound amateur - avoid.
- Default: Pixabay Music (free licence; can be downloaded automatically) or a library the user pays for
  (Artlist, Epidemic Sound). Pick by mood per scene: upbeat opening,
  playful for funny scenes, calm for sunsets, building for anticipation, emotional for the ending.
- Note: many Pixabay tracks are Content ID registered → a YouTube claim (not a strike) is possible;
  the licence allows monetised use. Record title, artist, URL, licence in `03_Project_Assets/music_credits/`.
- Mix: dialogue ≈ −19 dBFS speech-normalised, nat sound ≈ −27/−30, music levelled per track,
  ducked −13 dB under speech with look-ahead; master −14 LUFS, true peak −1 dB.
- Take inspiration from good travel vloggers the user likes, but never copy a channel's style wholesale.

## 7. Workflow
1. **Discover** (`scripts/discover.py` → `_work/meta.json` + day table): dates (camera clock vs GPS: GoPro GPMF GPSU,
   phone QuickTime/EXIF; file dates are usually copy times - `discover.py` warns when it had to use them;
   GoPro GPS times: `scripts/gopro_gps.py`), duration, resolution, HDR (HLG),
   rotation, GPS clusters → day-by-day table with offline place names. Show the table to the user.
2. **Look**: per-day contact sheets (photos: dedupe bursts by dHash + sharpness) and
   6-frame strips per video (`scripts/clip_strips.py`).
3. **Listen**: faster-whisper (GPU if available, else CPU), language `VLOG_LANG`, word timestamps, VAD
   (`scripts/transcribe.py`). Short repeated phrases on silent audio = hallucination; ignore them.
   Speech-to-text is noisy and Claude cannot listen: mark uncertain lines "(check)" for the user.
4. **Plan**: day-by-day plan → per-chapter script (Opening / Middle / Ending, `[V ####]`, `[P ####]`,
   `[REAL]`, `[VO]`, `[TEXT]`, `[SOUND]`, `[MUSIC]`, transitions, left-out list, questions).
   Save scripts in `04_Production_Notes/`. Get approval before rendering.
5. **Build**: engine (`scripts/engine.py`): ffmpeg decode → HLG→SDR tonemap → fit 1920×1080
   (portrait on blurred bg) → grade → OpenCV transforms/transitions → x264 intermediate; numpy audio
   mix; `write_master` adds vignette, ASS text, two-pass loudnorm. Photos via `scripts/prep_stills.py`
   (singles, side-by-side portrait pairs, burst flip-books). Underwater: `scripts/underwater_balance.py`.
   Copy `scripts/build_template.py` to `scripts/build.py` and fill in shots, music cues and titles
   (clip ids = file stems from meta.json). `python build.py plan` validates without rendering.
   Pick music beats with `scripts/music_analyze.py`; preview the edit with `scripts/storyboard_sheet.py`.
6. **Render**: chunked + resumable (`scripts/render_parts.py`, 4 parts with .done markers; re-running skips
   finished parts). Launch it as a detached process so a long render survives Claude Code's background-task
   limits: Windows `Start-Process python -ArgumentList render_parts.py -WindowStyle Hidden -RedirectStandardOutput log.txt -PassThru`;
   macOS/Linux `nohup python render_parts.py > log.txt 2>&1 &`. Expect roughly 1 h per 13 min of film on
   a 4-core laptop CPU; estimate from the user's hardware before starting.
   Only stop processes you started.
7. **QC** (`scripts/qc.py`): duration, streams, blackdetect, silencedetect (−45 dB / 1 s),
   ebur128 (−14 LUFS), frame grid across the whole film, ending fade, chapter titles, no excluded
   content. Fix and re-render if anything fails. Say plainly that audio balance was checked by
   measurement only.
8. **Deliver**: exact paths, length, what was checked, open questions. Ask before replacing or
   deleting any existing output file; offer to delete `_work/` afterwards.

## Output layout
```
YouTube_Vlog_Final/
  01_Trailer/<Name>_Trailer_30sec.mp4
  02_Full_Vlog/<Name>.mp4                  (1920x1080, 25 fps, H.264, AAC 48 kHz, -14 LUFS)
  03_Project_Assets/{music, music_credits, graphics/fonts, subtitles}
  04_Production_Notes/{footage_analysis.txt, editing_decisions.txt, processing_time.txt, scripts}
  _work/                                   (temp: meta, transcripts, sheets, stills, intermediates)
```

## Scripts (all read `VLOG_SRC`)
| Script | Purpose |
|---|---|
| `setup_check.py` | checks ffmpeg/ExifTool/Python packages/GPU/disk, prints install commands per OS |
| `discover.py` | inventory, dates, HDR, rotation, GPS, photo thumbnails, day table |
| `gopro_gps.py` | GoPro GPS (GPMF) timestamps to verify the camera clock |
| `clip_strips.py` | 6-frame strip per video for reviewing every clip |
| `transcribe.py` | faster-whisper transcripts with word timings + `dialogue.txt` |
| `photo_pick.py` | de-duplicate photo bursts, contact sheets of the best |
| `prep_stills.py` | 1920×1080 stills, portrait pairs, burst flip-books (from `stills.json`) |
| `music_analyze.py` | tempo + beat grid of the music tracks |
| `underwater_balance.py` | removes green/blue cast from underwater clips |
| `install_fonts.py` | downloads the OFL fonts into the project |
| `build_template.py` | edit decision list template → copy to `build.py` |
| `engine.py` | render engine (video, audio mix, titles, loudness) |
| `render_parts.py` | resumable chunked render of trailer + film |
| `storyboard_sheet.py` | one frame per planned shot, to review the edit before rendering |
| `qc.py` | technical QC of the finished files |
