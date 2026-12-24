# Shadow Farmer action test

Source for a silent, non-graphic eight-second fantasy test: 1280x720, 24 fps, 192 frames.
Rendered files go to `out/`, which git ignores.

**Verification:** Codex ran all eight motion tests and inspected rendered frames across the three camera setups.
The test shows a readable dodge, landing and golden-light reaction. The Shadow Farmer remains a
three-quarter-view cut-out, so the side camera does not show a fully rotated profile.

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
| 0.00–2.00 | Wide | Kid looks away, notices at 1.2 and flinches. Shadow steps out of the fog |
| 2.00–2.80 | Side, full body | Shadow coils back. Kid sinks into a crouch |
| 2.80–3.55 | Side | Shadow rushes in four strides. Kid steps aside, near foot then far foot |
| 3.55–5.00 | Side | Shadow's reach finds only air. Kid absorbs the landing and rises, feet planted |
| 5.00–6.62 | Close | Kid raises an open hand. Golden light gathers, then flares at 6.12 |
| 6.62–8.00 | Wide | Second pulse lands at 6.75. Shadow recoils as a silhouette and fades into fog |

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
- **Shadow too faint or too strong:** adjust `SHADOW_ALPHA` and `FRONT_FOG` in `action.py`.

## Limits

- Both characters are 2D cut-outs. The shadow keeps its three-quarter front view while rushing.
- Neither character changes size with depth.
- The valley plate is 1280x720, so it softens in the side and close shots.
