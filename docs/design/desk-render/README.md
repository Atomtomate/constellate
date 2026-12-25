# `docs/design/desk-render/` — the desk as a rendered object

The scripts behind the sample of round 11 in [`../rounds.md`](../rounds.md): one corner of the
steampunk desk built as real geometry and lit by a path tracer, after two drawn versions were
turned down for their materials and borders. They are kept, at the owner's request (2026-12-25),
so that the setup can be used again. They are a test, not a decision: whether the front page is
made this way is the owner's to say.

Nothing here is part of the product. The names on the dial are invented. No models, textures or
light probes are downloaded: geometry and materials are made by the scripts.

## What is here

| File | Holds |
|------|-------|
| `scene.py` | The layout of the sample, the camera, the render settings, the command line |
| `dk_parts.py` | The parts, each a function of position and size: frame with mitre, leather top, the Music instrument, name plate, corner fitting, drawers with knobs and label holders |
| `dk_geo.py` | Geometry helpers: lathe, bevelled plate from outlines, mitred rail, screws, grain coordinates |
| `dk_mat.py` | Procedural materials (walnut, aged brass, leather, glass, enamel, blued steel) and the light |
| `build_page.py` | Puts the render into `concept.html` as a WebP and lays vector stars and HTML names over it |

The rendered picture and the page are not kept here; they are built again by the two commands
below. The same input gives the same picture.

## Setting up and running

Blender 5.3 as a Python module (it needs Python 3.13), Cycles on the CPU:

    uv venv --python 3.13 .venv
    uv pip install --python .venv/bin/python bpy==5.3.1
    .venv/bin/python scene.py --out render.png          # 1600 x 1000, 64 samples, denoised
    python3 build_page.py render.png                    # needs Pillow; writes concept.html

On four cores the scene builds in 6 seconds and the full picture takes a little over 5 minutes.
To look closely without paying for the whole picture, render named crops in one session, given
as fractions of the frame from its bottom left, optionally at a multiple of the pixel density:

    .venv/bin/python scene.py --out look.png --multi A:0,0.15,0.30,0.62 C:0.44,0.38,0.83,1
    .venv/bin/python scene.py --out zoom.png --zoom 5 --multi S:0.055,0.28,0.085,0.33

The engraved lettering uses DejaVu Serif Bold from the system (`dk_parts.SERIF_BOLD`); the page
loads Besley. `scene.py` writes `layout.json` and `tooling.exr` beside itself.

## What makes it work

- **The camera is orthographic and looks straight down**, so the picture has no perspective and
  text laid over it in HTML stays true at every point. `layout.json` says where the dial, the
  arm's sighting ring and the label cards are, in pixels.
- **All light is at infinity** (`dk_mat.room`): a window with glazing bars, a small sun on its
  axis, a broad soft card, a weak fill. Shading therefore does not depend on where a thing stands
  on the desk, which is what would let instruments be rendered apart and set anywhere.
- **Seen from straight above, every flat face mirrors the zenith.** A bright zenith lays a grey
  veil over leather and wood; a dark one leaves flat brass dead. The card's soft edge passes just
  beyond the zenith, and brass plates are a little domed or wavy (`crown`, `wave`), so a plate runs
  from bright on the window's side to dark on the other.
- **Engraving is geometry without booleans** (`dk_geo.plate`): a 2D curve whose inner outlines
  are holes, extruded with a bevel, turns narrow holes into V grooves and round ones into
  countersinks. An outline nested inside a hole (the inside of a 0) gets its bevel the wrong way
  round; seen from above that does not show.
- **Wood is a solid texture** in a per-board space (`dk_geo.set_grain`), so the grain follows each
  board, turns at the mitre, and shows as end grain on any face that looks along it.
- **The leather is a dense mesh that is really displaced**; its tooled and gilt border is a
  picture the scripts draw (`dk_parts.tooling_image`). What is screwed onto it presses it down.
- **Glass lets shadow rays through** (`dk_mat.glass`), so the dial under it is lit without caustics.

## Adding to it

A new instrument is a function in `dk_parts.py` in the manner of `music_instrument`: build its
parts about the origin from `lathe` and `plate`, move them to their place, and return what it
presses into the leather and where an overlay may lie. `scene.build` sets the parts out.

## What it does not do yet

One corner only, at one width. Nothing is rendered apart from the desk, so exchanging an instrument
means rendering the picture again. The wood of wide boards is the weakest material. The years on
the scale are engraved, so they are part of the picture and not of the page.
