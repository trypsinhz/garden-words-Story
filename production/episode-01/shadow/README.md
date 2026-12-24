# Shadow Farmer action test

Source for a silent, non-graphic eight-second fantasy test: 1280x720, 24 fps, 192 frames.
Rendered files go to `out/`, which git ignores.

**Production:** The Claude Actions run exceeded its 60-turn limit and uploaded a report without
a patch. Codex applied the recovered shot plan, verified the motion tests, and rendered the preview.
The existing sound effects were edited into the delivered video separately.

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

The shot sequence holds the child's screen-left relationship to the Shadow Farmer.
All cut times are frame-aligned at 24 fps.

| Frames | Setup | Action |
| --- | --- | --- |
| 0–41 | Wide | Reveal the shadow through fog |
| 42–53 | Child close | The child reacts and looks right |
| 54–64 | Tilted shadow close | Eye glint and coil before the rush |
| 65–99 | Full-body side | Rush, near miss, planted landing and dust |
| 100–119 | Medium two-shot | The shadow raises its free arm again |
| 120–152 | Hand and face close | Hand light gathers, dips and releases at frame 150 |
| 153–191 | Wide return | Ring reaches the shadow at frame 154, followed by recoil and fog |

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
