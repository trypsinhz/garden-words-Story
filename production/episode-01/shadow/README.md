# Shadow Farmer action test

Source for a silent, non-graphic eight-second fantasy test: 1280x720, 24 fps, 192 frames.
Rendered files go to `out/`, which git ignores.

**Verification:** Codex ran all 13 motion tests after both implementation rounds and inspected
the rendered near-miss and flash frames. Round 2 widened the side-shot margin and reduced the
full-frame flash wash after the first render review. The source renders silently; sound effects
were mixed into the separate delivered preview.

## Run

Needs Python 3.9+, Pillow 9.1+ and ffmpeg with libx264. ffprobe is optional but enables the output check.

```sh
cd production/episode-01/shadow
python3 -m pip install "Pillow>=9.1"

python3 test_action.py               # 1. motion checks (no Pillow)
python3 render_action.py --parts     # 2. out/parts.png: check the cut lines
python3 render_action.py --sheet     # 3. out/sheet.png: a frame every 0.25 s
python3 render_action.py             # 4. out/shadow-action.mp4, checked with ffprobe
```

Other options: `--still 3.0` writes one frame, `--frames DIR` writes 192 PNGs without ffmpeg,
`--out FILE` and `--ffmpeg PATH` override the defaults.

## What happens

The kid is always screen left facing right, and the shadow is always screen right facing left.
Each camera is locked.

| Seconds | Camera | Action |
| --- | --- | --- |
| 0.00–1.20 | Wide | Kid looks away. Behind, a shape and two eyes show in the fog; at 0.8 its head and claw lift |
| 1.20–2.00 | Wide | Shadow steps at 1.20 and 1.76. Kid turns between 1.22 and 1.50 and flinches |
| 2.00–2.66 | Side, full body | Shadow coils back and holds from 2.50. Kid sinks into a crouch |
| 2.66–3.44 | Side | Shadow rushes. Kid pushes off at 2.88, near foot lands at 3.16 |
| 3.46 | Side | Near miss: the claw passes just in front of the hat brim as the kid leans back |
| 3.50–5.00 | Side | Kid's far foot lands at 3.50 with a burst of dirt, knees sink to 3.63, then the kid rises |
| 5.00–6.25 | Close | Hand rises by 5.50 and trembles. A small light point grows from 5.40 and dips at 6.12 |
| 6.25–6.37 | Close | One bright flash |
| 6.37–8.00 | Wide | Light ring reaches the shadow at 6.42. It reels back, steps at 6.69 and 6.97, fades into fog |

### Sound cues

Frame = seconds × 24. No audio is made here.

| Seconds | Frame | Cue |
| --- | --- | --- |
| 0.80 | 19 | Shadow stirs |
| 1.20, 1.76 | 29, 42 | Heavy footfalls |
| 2.50–2.66 | 60–64 | Held breath, near silence |
| 2.66 | 64 | Rush starts; strides land at 2.96, 3.08, 3.26, 3.44 (frames 71, 74, 78, 83) |
| 3.16 | 76 | Kid's light step |
| 3.46 | 83 | Claw whoosh, closest point |
| 3.50 | 84 | Kid's main landing and dirt |
| 5.40–6.12 | 130–147 | Light point builds, trembling |
| 6.12–6.21 | 147–149 | Dip before the flash |
| 6.25 | 150 | Flash |
| 6.375 | 153 | Cut to wide |
| 6.42 | 154 | Ring hits, recoil starts |
| 6.69, 6.97, 7.29 | 161, 167, 175 | Shadow's stumbling steps |

## How it works

- `action.py` holds the acting keys, foot plants and leg maths for both characters. A planted foot
  stays fixed on the ground, and the hips drop when a leg would otherwise over-reach.
- `render_action.py` imports `../walk/render_walk.py` and draws its `Child` rig unchanged, at each
  camera's zoom. It also reuses that file's fog, part cutting, encoding and output check.
- The shadow is a second cut-out rig from `refs/shadow.png`: head, torso, sleeves, thighs, shins,
  boots and pitchfork. The fork stays upright, like a staff.
- The ref hides the shadow's free hand in a pocket, so its forearms and open hand are drawn in code.
- The kid's open hand comes from `../walk/refs/kid-surprise.png`. It replaces the walk hand on the
  cut at 5.0 s, so the swap is hidden.

## If something looks wrong

- **Cut edges or gaps:** adjust `Cut regions` or `OPEN_HAND` in `render_action.py`.
- **Timing or acting:** edit the key lists in `action.py`, then rerun the tests.
- **Dirt, claw streak or flash too strong:** adjust `DUST`, `SWIPE` or `FLASH` in `action.py`.
- **Shadow too faint or too strong:** adjust `SHADOW_ALPHA` and `FRONT_FOG` in `action.py`.

## Limits

- Both characters are 2D cut-outs. The shadow keeps its three-quarter front view while rushing.
- Neither character changes size with depth.
- The valley plate is 1280x720, so it softens in the side and close shots.
