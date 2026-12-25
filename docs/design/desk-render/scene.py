"""One corner of the desk, rendered with Cycles from straight above (orthographic).

    python scene.py --out render.png [--scale 0.5] [--samples 64] [--zoom 2]
                    [--multi A:0,0.15,0.3,0.62 B:0.44,0.38,0.83,1]

--multi renders named crops in one session, each given as fractions of the frame (origin bottom
left) and saved as <out>-<name>.png; --zoom multiplies pixel density, so a detail can be looked
at closely without rendering the whole picture large.
Writes layout.json beside the output: where the dial and the label cards are, in pixels of the
full picture, for build_page.py.
"""

import argparse
import json
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dk_mat as mat  # noqa: E402
import dk_parts as parts  # noqa: E402

VIEW_W, VIEW_H = 56.0, 35.0  # centimetres shown
PX_W, PX_H = 1600, 1000
X0, Y0 = 1.4, 8.2  # outer corner of the frame
EX, EY = X0 + parts.FRAME_W, Y0 + parts.FRAME_W  # where the leather begins


def materials():
    """Every material of the sample, by the names the parts ask for."""
    return {
        "wood_frame": mat.wood("walnut_frame", ring_freq=4.8, gloss=0.33, tone=1.30, coat=0.35),
        "wood_carcass": mat.wood("walnut_carcass", ring_freq=4.2, gloss=0.38, tone=1.15, coat=0.15),
        "wood_drawer": mat.wood(
            "walnut_drawer", ring_freq=3.6, gloss=0.32, tone=1.40, warm=1.05, band_k=0.7, coat=0.3
        ),
        "brass_turned": mat.brass("brass_turned", "turned", rough=0.25, aniso=0.45),
        "brass_bezel": mat.brass("brass_bezel", "turned", rough=0.21, aniso=0.55, tarnish=0.4),
        "brass_scale": mat.brass(
            "brass_scale", "turned", rough=0.27, aniso=0.5, tarnish=0.35, patina_d=0.06
        ),
        "brass_knurl": mat.brass(
            "brass_knurl", "cast", rough=0.24, tarnish=0.5, patina_d=0.07, bevel_r=0.006
        ),
        "brass_knob": mat.brass("brass_knob", "turned", rough=0.20, aniso=0.5, tarnish=0.45),
        "brass_fitting": mat.brass("brass_fitting", "brushed", rough=0.26, tarnish=0.5, wave=0.10),
        "brass_label": mat.brass(
            "brass_label", "brushed", rough=0.26, tarnish=0.5, crown=(0.010, 0.025)
        ),
        "brass_plate": mat.brass(
            "brass_plate", "brushed", rough=0.23, tarnish=0.4, patina_d=0.09, crown=(0.005, 0.018)
        ),
        "brass_screw": mat.brass(
            "brass_screw", "cast", rough=0.26, tarnish=0.6, patina_d=0.05, bevel_r=0.006
        ),
        "gilt": mat.brass("gilt", "cast", rough=0.3, tarnish=0.1, bevel_r=0),
        "steel_screw": mat.steel("steel_screw"),
        "blued": mat.blued_steel("blued_steel"),
        "enamel": mat.enamel("dial_enamel"),
        "glass": mat.glass("glass"),
        "paper": mat.paper("card"),
        "fill": mat.dark("fill"),
        "cut": mat.dark("cut", (0.020, 0.014, 0.008), metallic=0.6, rough=0.5),
        "cut_plate": mat.dark("cut_plate", (0.075, 0.048, 0.020), metallic=1.0, rough=0.40),
    }


def build():
    """Set out the corner: frame, leather, instrument, plate, fitting, drawers."""
    m = materials()
    parts.frame_corner(X0, Y0, 62.0, 40.0, m["wood_frame"])
    parts.corner_fitting(X0, Y0, m["brass_fitting"], m["brass_screw"])
    ring = parts.music_instrument(35.6, 24.35, m)
    plate_c = (14.6, 28.2)
    parts.name_plate(
        "Music",
        plate_c[0],
        plate_c[1],
        m["brass_plate"],
        m["fill"],
        m["cut_plate"],
        m["brass_screw"],
    )
    parts.leather_top(
        EX,
        EY,
        58.0,
        37.0,
        lambda img: mat.leather("leather", img),
        pressers=ring["pressers"] + [("rect", plate_c[0], plate_c[1], 10.2, 2.5, 0.05, 0.5)],
        tex_path=os.path.join(HERE, "tooling.exr"),
    )
    drawers = [(4.67, 31.7), (34.42, 62.0)]
    parts.drawer_bank(X0 + 0.5, Y0, drawers, m)
    # where vector text can be laid: the cards of the label holders (centre, size; cm)
    ring["cards"] = [((a + b - 0.12) / 2, 3.3, 4.35, 1.42) for a, b in drawers]
    return ring


def camera(scene):
    """Straight down, orthographic, the frame exactly VIEW_W by VIEW_H."""
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = VIEW_W
    cd.clip_start = 0.1
    cd.clip_end = 200
    ob = bpy.data.objects.new("cam", cd)
    scene.collection.objects.link(ob)
    ob.location = (VIEW_W / 2, VIEW_H / 2, 60)
    scene.camera = ob


def settings(scene, a):
    """Cycles on the CPU, denoised, with a photographic view transform."""
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.device = "CPU"
    c.samples = a.samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = a.noise
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.max_bounces = 8
    c.diffuse_bounces = 2
    c.glossy_bounces = 4
    c.transmission_bounces = 8
    c.transparent_max_bounces = 8
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 8.0
    c.filter_width = 1.5
    r = scene.render
    r.resolution_x = int(PX_W * a.scale * a.zoom)
    r.resolution_y = int(PX_H * a.scale * a.zoom)
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 30
    r.filepath = a.out
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = a.look
    scene.view_settings.exposure = a.exposure
    r.threads_mode = "AUTO"


def main():
    """Build the scene, render it or the named crops, and write layout.json."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "render.png"))
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--zoom", type=float, default=1.0)
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--noise", type=float, default=0.02)
    ap.add_argument("--exposure", type=float, default=-0.2)
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--multi", nargs="*", help="name:x0,y0,x1,y1 crops rendered in one session")
    a = ap.parse_args()

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    ring = build()
    mat.room(scene)
    camera(scene)
    settings(scene, a)
    t1 = time.time()
    if a.multi:
        base = a.out[:-4]
        for spec in a.multi:
            name, box = spec.split(":")
            r = scene.render
            r.use_border = True
            r.use_crop_to_border = True
            r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = [
                float(v) for v in box.split(",")
            ]
            r.filepath = "%s-%s.png" % (base, name)
            tt = time.time()
            bpy.ops.render.render(write_still=True)
            print("CROP %s %.1fs" % (name, time.time() - tt))
    else:
        bpy.ops.render.render(write_still=True)
    t2 = time.time()
    k = PX_W / VIEW_W
    layout = {
        "px": [PX_W, PX_H],
        "cm": [VIEW_W, VIEW_H],
        "dial": {
            "cx": ring["center"][0] * k,
            "cy": (VIEW_H - ring["center"][1]) * k,
            "r": ring["dial_r"] * k,
        },
        "cards": [
            {"cx": c[0] * k, "cy": (VIEW_H - c[1]) * k, "w": c[2] * k, "h": c[3] * k}
            for c in ring["cards"]
        ],
        "arm_deg": ring["arm_deg"],
        "lunette": ring["lunette_cm"] * k,
        "build_s": round(t1 - t0, 1),
        "render_s": round(t2 - t1, 1),
        "samples": a.samples,
        "scale": a.scale,
    }
    with open(os.path.join(os.path.dirname(a.out), "layout.json"), "w") as f:
        json.dump(layout, f, indent=1)
    print("BUILD %.1fs RENDER %.1fs -> %s" % (t1 - t0, t2 - t1, a.out))


if __name__ == "__main__":
    main()
