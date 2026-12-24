# Shot 1.01: opening walk

Source for a silent six-second animation: 1280x720, 24 fps, 144 frames, locked camera.
It follows shot 1.01 in `brief/episode-01/index.html`. Rendered files go to `out/`, which git ignores.

**Verification:** Codex ran the eight timeline tests and rendered a captioned 6-second MP4.
The preferred hip height was lowered to limit vertical frame-to-frame jumps while keeping foot contacts fixed.
The Thai subtitle uses a Latin fallback for its question mark when necessary.

## Run

Needs Python 3.9+, Pillow 9.1+ and ffmpeg with libx264. ffprobe is optional but enables the output check.

```sh
cd production/episode-01/walk
python3 -m pip install "Pillow>=9.1"

python3 test_timeline.py              # 1. foot, knee, arm and timing checks (no Pillow)
python3 render_walk.py --parts        # 2. out/parts.png: check the cut lines
python3 render_walk.py --sheet        # 3. out/sheet.png: a frame every 0.25 s
python3 render_walk.py                # 4. out/shot-1-01-walk.mp4
python3 render_walk.py --caption --font /path/to/NotoSansThai-Bold.ttf --out out/captioned.mp4
```

After encoding, the script uses ffprobe to require one video stream, no audio, 1280x720, 24 fps,
144 frames and 6.000 s, and exits with an error otherwise.

Other options: `--still 3.0` writes one frame, `--frames DIR` writes 144 PNGs without ffmpeg,
`--ffmpeg PATH` picks a binary. Without `--font`, `--caption` looks for common Thai system fonts.

## What happens

| Seconds | Action |
| --- | --- |
| 0.00–2.00 | Walks slowly from the left. Feet land at 0.26, 0.72, 1.18, 1.64 and 2.00 s |
| 2.00–2.70 | Stops, then the head and body turn to look back, screen left |
| 2.70–4.00 | Shoulders drop, weight moves to the back foot, one arm lifts slightly |
| 4.00–4.95 | Mouth moves for “ทางกลับอยู่ไหนนะ?” (caption 3.75–5.25, if enabled) |
| 5.00–5.60 | Head turns to the GARDEN sign, the body follows, weight moves forward |
| 5.60–6.00 | Holds on the sign |

The brief's opening-frame note says the child stands still, but its timing says the child walks
during 0–2 s. This version follows the timing.

## How it works

- `timeline.py` holds the acting keys and leg maths. Each planted foot has a fixed ground position,
  and the hip height adapts so the leg can always reach it.
- `render_walk.py` cuts the torso, arm and leg from `refs/kid.png` and the head from
  `refs/kid-surprise.png`. It also draws the sign and fog. The refs are only read.
- Both legs use the screen-right leg and both arms the screen-left arm, so boots and elbows point
  the right way for the walk. The far limbs are darker.
- Denim is copied over the hands that rest on the hips in the ref.
- The head is mirrored to face right. A sideways warp turns it, and a blink hides the swap.
- The open mouth is retouched to a closed one, except during the line and the final reaction.

## If something looks wrong

- **Cut edges, leftover fingers or gaps:** adjust the `Cut regions` block in `render_walk.py`.
  Those coordinates were read by eye from the refs, so expect to tune them. The hand beside the
  cheek in `kid-surprise.png` is the tightest cut (`HEAD`).
- **Mouth or blink patches:** adjust `MOUTH` and `EYES`.
- **Timing or acting:** edit the key lists at the top of `timeline.py`, then rerun the tests.

## Limits

- This is a 2D cut-out. The turn is a warp and mirror, not newly drawn angles, and the feet keep
  facing right while the child looks back.
- The child does not change size with depth; the path climbs only about 16 px during the walk.
- Fog and sign details use fixed random seeds, so renders repeat with the same Pillow version.
