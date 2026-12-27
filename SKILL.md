---
name: travel-vlog-editor
description: Turn a folder of the user's personal trip footage (GoPro / iPhone videos, photos, Live Photos) into a story-driven Hindi family travel vlog with a trailer. Use when the user asks to make, edit, re-cut or plan a vlog / trip video / trailer from a footage folder, or asks about dates and places in their footage.
---

# Travel vlog editor (Hindi family trips)

The user makes YouTube vlogs of their own family trips.
They speak Hindi on camera. They care most about STORY, humour and good-looking people, not flashy edits.

## 0. Ground rules (non-negotiable)
- Never modify, rename, move or delete source files. All output goes in `<source>/YouTube_Vlog_Final/`.
- Never invent events, dialogue or facts. Unknown facts become `___` blanks for the user, never guesses.
- Do not render until the user approves the plan/script when they are in planning mode
  ("do not run now, we are making a plan" = STOP all running work immediately and only plan).
- Give a realistic time estimate (from the actual hardware) before heavy work.
- Personal data (GPS, faces, names, email) never goes to outside services. Reverse-geocode offline.

## 1. Content rules
- SKIP: alcohol / drinks of any kind (ask if unsure, e.g. iced coffee), kisses, boarding passes,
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
- Without voice-over, carry the story with: real lines, Hinglish on-screen text
  (e.g. "2 HOURS LATER..."), time jumps, setup → payoff cuts. Scenes with no talk are
  "experience" scenes — give them a clear start/end but never fake a conflict.
- Offer an optional user-recorded voice-over: give `[VO]` prompts with `___` blanks.
- Shots last as long as the moment needs (5–15 s+). Beat-cut only for short montages/travel bits.
- Real sound leads (voices, market noise, waves, engines); music is a bed and can drop out.
- Length = what the story needs. User accepts up to ~30 min; never pad.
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
- On-screen text and scripts in **Hinglish** (Hindi written in English letters):
  "Woh ladki jo sabse alag hai... woh sabse chidchidi hai 😄". Not Devanagari, not translated.
- Fonts (installed per-user, OFL; copy to `03_Project_Assets/graphics/fonts`): Latin titles Anton /
  Poppins / Playfair; Devanagari if ever needed: Mukta ExtraBold (captions), Khand Bold (titles),
  Yatra One (funny pop-ups), Kalam (handwritten), Rozha One, Tiro Devanagari Hindi, Amita.
  Never fall back to Nirmala UI.
- Burn text with ASS via libass (correct shaping). Keep text off faces.

## 6. Music
- Modern music only. Never Kevin MacLeod "Carefree" / "Life of Riley" or similar dated stock.
  Self-synthesised tracks were judged "not that good".
- Default: Pixabay Music (can be downloaded autonomously). Pick by mood per scene: upbeat opening,
  playful for funny scenes, calm for sunsets, building for anticipation, emotional for the ending.
- Note: many Pixabay tracks are Content ID registered → a YouTube claim (not a strike) is possible;
  the licence allows monetised use. Record title, artist, URL, licence in `03_Project_Assets/music_credits/`.
- Mix: dialogue ≈ −19 dBFS speech-normalised, nat sound ≈ −27/−30, music levelled per track,
  ducked −13 dB under speech with look-ahead; master −14 LUFS, true peak −1 dB.
- Style reference the user shared: Suitcase Monkey travel vlogs — inspiration only, do not copy.

## 7. Workflow
1. **Discover**: exiftool/ffprobe all files → dates (camera clock vs GPS: GoPro GPMF GPSU,
   iPhone QuickTime/EXIF; file mtimes are copy times, ignore), duration, resolution, HDR (HLG),
   rotation, GPS clusters → day-by-day table with offline place names. Show the table to the user.
2. **Look**: per-day contact sheets (photos: dedupe bursts by dHash + sharpness) and
   6-frame strips per video (`scripts/clip_strips.py`).
3. **Listen**: faster-whisper large-v3-turbo on GPU, Hindi, word timestamps, VAD
   (`scripts/transcribe.py`). Short repeated phrases on silent audio = hallucination; ignore them.
   Speech-to-text is noisy and Claude cannot listen: mark uncertain lines "(check)" for the user.
4. **Plan**: day-by-day plan → per-chapter script (Opening / Middle / Ending, `[V ####]`, `[P ####]`,
   `[REAL]`, `[VO]`, `[TEXT]`, `[SOUND]`, `[MUSIC]`, transitions, left-out list, questions).
   Save scripts in `04_Production_Notes/`. Get approval before rendering.
5. **Build**: engine (`scripts/engine.py`): ffmpeg decode → HLG→SDR tonemap → fit 1920×1080
   (portrait on blurred bg) → grade → OpenCV transforms/transitions → x264 intermediate; numpy audio
   mix; `write_master` adds vignette, ASS text, two-pass loudnorm. Photos via `scripts/prep_stills.py`
   (singles, side-by-side portrait pairs, burst flip-books). Underwater: `scripts/underwater_balance.py`.
   Write the project's `build.py` (edit decision list) next to the scripts.
6. **Render**: chunked + resumable (`scripts/render_parts.py`, 4 parts with .done markers), launched as a
   detached Windows process (PowerShell `Start-Process -WindowStyle Hidden ... -PassThru`) so Claude
   Code's low-memory reaper cannot kill it (on a 4-core laptop CPU with 8 GB RAM: ~1 h per 13 min of film).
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

## Tools on this machine
- ffmpeg (full build, with libass and libx264). Set env `FFMPEG` to its path if it is not on PATH.
- Scripts read the footage folder from env `VLOG_SRC`; optional: `VLOG_EXCLUDE`, `VLOG_STILLS`, `VLOG_FILM`, `VLOG_TRAILER`.
- `render_parts.py` / `storyboard_sheet.py` import `build.py`: the project's own edit decision list (shots, music cues, titles) that you write per project.
- ExifTool; Python with faster-whisper (CUDA), numpy, scipy, opencv-python, pillow, pillow-heif, librosa, reverse_geocoder.

