# Full run-through video

One landscape video (1920×1080, about 7 minutes) of NutriSense being used, following one child's case, Budi
Fanggidae, through six chapters:

1. Ibu Maria signs in, measures Budi, reads the result and reports a danger sign.
2. The Kader gets the emergency alert and handles the case.
3. The doctor reviews the AI result.
4. The health officer checks the dashboard and approves Budi's package.
5. Ibu Maria reads the messages, gets the package code, uses NutriScan and Nuri, and checks her pregnancy.
6. The Kader opens the locker and measures Budi again, including head circumference.

The app is shown in Indonesian. The captions next to the phone are in English. All people and values are demo data.

## Record it

The video is made the same way as the mothers' videos in `../mom-videos` (same finger, rings and music).

1. Serve the API and a same-origin web build on port 8000, with a fresh demo database. Copy
   `walk-stage.html`, `gsap.min.js` (from `gsap@3.13.0`) and the app fonts (`fonts/PJS-*.ttf`) into the web
   directory. `../mom-videos/record.sh` shows each step.
2. `SLOW=3 node walk.mjs <out-dir>` writes the frames, `frames.txt` and `beats.json`. A step that fails is
   listed in `warnings.txt`, and the recording carries on.
3. Encode with ffmpeg and add music with `../mom-videos/mom_music.py`, as in `../mom-videos/record.sh`.
