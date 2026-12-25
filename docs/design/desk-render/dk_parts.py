"""The parts of the desk, each a function of its position and size, so that more of them can be
set out later: the moulded frame, the padded leather, the Music instrument, a name plate,
a corner fitting, drawer fronts with knobs and label holders. Units are centimetres; z = 0 is the
crown of the leather."""

import math

import bpy
import numpy as np

import dk_geo as geo
from dk_geo import arc, circle, lathe, plate, rail, round_poly, rrect, set_grain, xform

SERIF_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FRAME_W = 4.5  # width of the frame moulding
FRAME_TOP = 1.10  # height of its flat above the leather crown
FRAME_FLAT = 2.38  # where the middle of that flat lies, from the outer edge
LUNETTE_AT = 3.95  # how far along the arm its sighting ring sits
SCREWS = {}


def screw(name, r, loc, rot, mat):
    """Place one slotted screw; meshes are shared per radius."""
    if r not in SCREWS:
        SCREWS[r] = geo.screw_mesh("screw%03d" % round(r * 100), r, dome=r * 0.085)
        SCREWS[r].materials.append(mat)
    return geo.place(name, SCREWS[r], loc, rot)


# ---------------------------------------------------------------- frame


def frame_profile(depth=1.9):
    """The frame's section from its outer edge (u = 0) inward: thumbnail, fillet, ogee, fillet,
    flat, quirk, a bead standing a little proud, fillet, cove, and the step down to the leather."""
    T = FRAME_TOP
    p = [(0.0, -depth, 0)]
    p += [(x, z, 0) for x, z in arc(0.36, -0.30, 0.36, 180, 90, 9)]
    p += [(0.44, 0.06, 0.015), (0.44, 0.18, 0.02)]
    for t in np.linspace(0, 1, 19)[1:-1]:
        p.append((0.44 + 0.96 * t, 0.18 + (T - 0.12 - 0.18) * (1 - math.cos(math.pi * t)) / 2, 0))
    p += [(1.40, T - 0.12, 0), (1.46, T - 0.12, 0.012), (1.46, T, 0.03)]
    p += [(3.30, T, 0.025), (3.34, T - 0.20, 0.008)]
    p += [(x, z, 0) for x, z in arc(3.66, T - 0.22, 0.30, 172, 8, 17)]
    p += [(3.985, T - 0.21, 0.008), (4.06, T - 0.21, 0.012)]
    p += [(x, z, 0) for x, z in arc(4.40, T - 0.21, 0.34, 180, 270, 11)][1:]
    p += [(FRAME_W, T - 0.55, 0.03), (FRAME_W, -depth, 0)]
    return round_poly([(a, b) for a, b, _ in p], [c for _, _, c in p], seg=3)


def frame_corner(x0, y0, len_x, len_y, mat, seed=3):
    """The bottom and the left board of the frame, mitred at the outer corner (x0, y0)."""
    prof = frame_profile()
    bottom = rail("frame_bottom", prof, (x0, y0), (1, 0), len_x, inward=1, mat=mat)
    left = rail("frame_left", prof, (x0, y0), (0, 1), len_y, inward=-1, mat=mat)
    set_grain(bottom, "x", seed, pith=(13.0, 4.0))
    set_grain(left, "y", seed + 1, pith=(-16.0, 5.0))
    return bottom, left


def corner_fitting(x0, y0, mat, screw_mat, arm=6.1, half_w=0.72, thick=0.28):
    """A brass L over the mitre, on the frame's flat: bevelled edges, three screws."""
    cx, cy = x0 + FRAME_FLAT, y0 + FRAME_FLAT
    hw = half_w
    p = [(cx - hw, cy - hw, 0.32)]
    p += [(x, y, 0) for x, y in arc(cx + arm, cy, hw, -90, 90, 17)]
    p += [(cx + hw, cy + hw, 0.42)]
    p += [(x, y, 0) for x, y in arc(cx, cy + arm, hw, 0, 180, 17)]
    outline = round_poly([(a, b) for a, b, _ in p], [c for _, _, c in p], seg=8)
    holes = [
        (cx, cy),
        (cx + arm - 0.05, cy),
        (cx, cy + arm - 0.05),
        (cx + arm * 0.5, cy),
        (cx, cy + arm * 0.5),
    ]
    bev = 0.11
    ob = plate(
        "corner_fitting",
        [outline] + [circle(hx, hy, 0.275, 40) for hx, hy in holes],
        thick / 2 - bev,
        bev,
        mat=mat,
        loc=(0, 0, FRAME_TOP + thick / 2),
    )
    rnd = np.random.default_rng(11)
    for i, (hx, hy) in enumerate(holes):
        screw(
            "corner_screw%d" % i,
            0.24,
            (hx, hy, FRAME_TOP + thick - 0.03),
            rnd.uniform(0, math.pi),
            screw_mat,
        )
    return ob


# ---------------------------------------------------------------- leather


def tooling_image(path, x0, y0, x1, y1, ex0, ey0, ppcm=64):
    """Draw the tooled border of the leather: R = how deep the tool pressed, G = where gold was
    laid. (ex0, ey0) is the leather's corner at the frame; lines run parallel to those two edges
    and meet square, with a rosette where they cross."""
    W = int((x1 - x0) * ppcm)
    H = int((y1 - y0) * ppcm)
    X = x0 + (np.arange(W) + 0.5) / ppcm
    Y = y0 + (np.arange(H) + 0.5) / ppcm
    X, Y = np.meshgrid(X, Y)
    d1, d2 = X - ex0, Y - ey0
    d = np.minimum(d1, d2)
    aa = 1.1 / ppcm

    def cov(sd):
        return np.clip(0.5 - sd / aa, 0, 1)

    tool = np.zeros_like(X)
    gold = np.zeros_like(X)
    for dc, w, gd in ((0.98, 0.085, 1), (1.66, 0.05, 1), (0.70, 0.03, 0), (1.80, 0.022, 0)):
        c = cov(np.abs(d - dc) - w / 2)
        tool = np.maximum(tool, c)
        gold = np.maximum(gold, c * gd)
    dc, p = 1.32, 0.52
    s = np.where(d2 < d1, X - (ex0 + dc), Y - (ey0 + dc)) - 0.62
    t = (s % p) - p / 2
    e = d - dc
    on = s > -0.08
    loz = cov((np.abs(t) / 0.165 + np.abs(e) / 0.105 - 1.0) * 0.09) * on
    dot = cov(np.hypot(np.abs(t) - p / 2, e) - 0.038) * (s > 0.1)
    rx, ry = X - (ex0 + dc), Y - (ey0 + dc)
    rr = np.hypot(rx, ry)
    th = np.arctan2(ry, rx)
    petal = cov(np.maximum(rr - 0.30, 0.115 - rr)) * cov((0.25 - np.cos(4 * th)) * 0.08)
    ros = np.maximum(cov(rr - 0.07), petal)
    motif = np.maximum(np.maximum(loz, dot), ros)
    tool = np.maximum(tool, motif)
    gold = np.maximum(gold, motif)
    px = np.zeros((H, W, 4), dtype=np.float32)
    px[..., 0] = tool
    px[..., 1] = gold
    px[..., 3] = 1
    img = bpy.data.images.new("tooling", W, H, alpha=False, float_buffer=True, is_data=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = path
    img.file_format = "OPEN_EXR"
    img.save()
    img.colorspace_settings.name = "Non-Color"
    return img


def leather_top(
    ex0,
    ey0,
    x1,
    y1,
    make_mat,
    tex_path,
    pressers=(),
    step=0.025,
    drop=0.32,
    swell=1.25,
):
    """The padded leather inside the frame corner (ex0, ey0), reaching to (x1, y1).

    It dives under the frame at its edges and swells to z = 0 over `swell` cm. `pressers` are the
    things screwed down onto it, which sink in and make it pillow around them:
    ('circle', cx, cy, r, depth, falloff) or ('rect', cx, cy, w, h, depth, falloff).
    The tooling picture is written to `tex_path`.
    """
    xa, ya = ex0 - 0.3, ey0 - 0.3
    xs = np.arange(xa, x1 + step, step)
    ys = np.arange(ya, y1 + step, step)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    k = 4.0
    d = -np.log(np.exp(-k * np.clip(X - ex0, -1, 40)) + np.exp(-k * np.clip(Y - ey0, -1, 40))) / k
    t = np.clip(d / swell, 0, 1)
    Z = -drop * (1 - t) ** 2.6
    Z += 0.022 * np.exp(-(((d - swell * 0.95) / 0.8) ** 2))
    for pr in pressers:
        if pr[0] == "circle":
            _, cx, cy, r, depth, fall = pr
            dist = np.maximum(np.hypot(X - cx, Y - cy) - r, 0)
        else:
            _, cx, cy, w, h, depth, fall = pr
            qx = np.maximum(np.abs(X - cx) - w / 2, 0)
            qy = np.maximum(np.abs(Y - cy) - h / 2, 0)
            dist = np.hypot(qx, qy)
        Z -= depth * np.exp(-((dist / fall) ** 1.6))
    rnd = np.random.default_rng(5)
    for _ in range(14):
        fx, fy = rnd.normal(0, 0.9, 2)
        ph = rnd.uniform(0, 6.28)
        Z += 0.0045 * np.sin(fx * X + fy * Y + ph)
    P = np.stack([X, Y, Z], -1)
    me = geo.mesh_from_grid("leather", P)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    uv = (
        np.stack([(X - xa) / (xs[-1] - xa), (Y - ya) / (ys[-1] - ya)], -1)
        .reshape(-1, 2)
        .astype(np.float32)
    )
    vi = np.zeros(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", vi)
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", uv[vi].ravel())
    img = tooling_image(tex_path, xa, ya, xs[-1], ys[-1], ex0, ey0)
    me.materials.append(make_mat(img))
    return geo.link(bpy.data.objects.new("leather", me))


# ---------------------------------------------------------------- name plate


def plaque_outline(w, h, r, inset=0.0, seg=10):
    """A rectangle with scooped corners, optionally inset by a constant distance."""
    R = r + inset
    a_lo = math.degrees(math.asin(min(inset / R, 1.0)))
    pts = []
    for sx, sy, hi, lo in ((1, -1, 180, 90), (1, 1, 270, 180), (-1, 1, 360, 270), (-1, -1, 90, 0)):
        pts += arc(sx * w / 2, sy * h / 2, R, hi - a_lo, lo + a_lo, seg + 1)
    return pts


def name_plate(
    text,
    cx,
    cy,
    mat,
    fill_mat,
    cut_mat,
    screw_mat,
    w=10.6,
    h=2.9,
    size=1.78,
    z_base=-0.05,
    thick=0.36,
    bevel=0.12,
):
    """A thick brass plate with scooped corners, a cut border line, two screws and the name
    engraved: the letters are V-cut geometry, standing over a blackened floor."""
    half = thick / 2 - bevel
    outs = [plaque_outline(w, h, 0.40)]
    outs += [plaque_outline(w, h, 0.40, 0.27), plaque_outline(w, h, 0.40, 0.335)]
    sx = w / 2 - 0.95
    outs += [circle(-sx, 0, 0.235, 40), circle(sx, 0, 0.235, 40)]
    outs += geo.glyph_outlines(text, SERIF_BOLD, size)
    zc = z_base + thick / 2

    def cut(x, y):
        return (
            (np.abs(x) < w / 2 - 0.2)
            & (np.abs(y) < h / 2 - 0.2)
            & (np.hypot(np.abs(x) - sx, y) > 0.33)
        )

    ob = plate(
        "plate_" + text, outs, half, bevel, mat=mat, loc=(cx, cy, zc), engrave=(cut_mat, cut)
    )
    floor = plate(
        "plate_floor_" + text,
        [plaque_outline(w, h, 0.40, 0.14)],
        0.02,
        0.0,
        mat=fill_mat,
        loc=(cx, cy, zc - half - 0.02 + 0.006),
    )
    rnd = np.random.default_rng(len(text) + int(cx * 7))
    for i, px in enumerate((-sx, sx)):
        screw(
            "plate_screw_%s%d" % (text, i),
            0.20,
            (cx + px, cy, z_base + thick - 0.03),
            rnd.uniform(0, math.pi),
            screw_mat,
        )
    return ob, floor


# ---------------------------------------------------------------- the Music instrument


def year_angle(i, n, frac=0.0):
    """Angle of year slot i of n (radians, counter-clockwise from +x); slots run clockwise from
    the top."""
    return math.radians(90.0 - (i + frac) * 360.0 / n)


def chapter_ring(years, r_in, r_out, seat, mat, cut_mat, thick=0.10, bevel=0.03):
    """The engraved scale: an annulus with a long tick at each new year, short ticks for the
    months, and the year numerals set digit by digit along the arc, all cut as V grooves."""
    n = len(years)
    outs = [circle(0, 0, r_out, 720), circle(0, 0, r_in, 720)]

    def tick(a, ra, rb, w):
        q = [(ra, -w / 2), (rb, -w / 2), (rb, w / 2), (ra, w / 2)]
        return xform(q, a)

    t0 = r_in + 0.075
    for i in range(n):
        outs.append(tick(year_angle(i, n), t0, t0 + 0.40, 0.065))
        for m in range(1, 12):
            long = m % 3 == 0
            outs.append(
                tick(
                    year_angle(i, n, m / 12),
                    t0,
                    t0 + (0.24 if long else 0.14),
                    0.05 if long else 0.04,
                )
            )
    size = 0.66
    r_txt = r_in + 0.80
    adv = 0.70 * size
    for i, y in enumerate(years):
        a_mid = year_angle(i, n, 0.5)
        for kk, ch in enumerate(str(y)):
            a = a_mid - (kk - 1.5) * adv / r_txt
            for o in geo.glyph_outlines(ch, SERIF_BOLD, size, res=4):
                o = xform(o, a - math.pi / 2)
                outs.append(xform(o, 0, r_txt * math.cos(a), r_txt * math.sin(a)))
    # the index mark at the top, between the last year and the first
    outs.append(
        xform([(r_out - 0.11, 0.0), (r_out - 0.40, 0.13), (r_out - 0.40, -0.13)], math.pi / 2)
    )
    ob = plate(
        "chapter_ring",
        outs,
        thick / 2 - bevel,
        bevel,
        mat=mat,
        engrave=(
            cut_mat,
            lambda x, y: (np.hypot(x, y) > r_in + 0.06) & (np.hypot(x, y) < r_out - 0.06),
        ),
    )

    def cone(co):
        r = np.hypot(co[:, 0], co[:, 1])
        co[:, 2] += seat(r) + thick / 2
        return co

    geo.deform(ob, cone)
    return ob


def flange_outline(R, ear_c, ear_r, ear_angles_deg, n=1440, k=14.0):
    """A disc with rounded ears for its fixing screws, blended into the rim."""
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    acc = np.exp(k * np.full_like(th, R))
    for a in ear_angles_deg:
        ph = (th - math.radians(a) + math.pi) % (2 * math.pi) - math.pi
        s = ear_c * np.sin(ph)
        inside = (np.abs(s) < ear_r) & (np.cos(ph) > 0)
        rr = np.where(inside, ear_c * np.cos(ph) + np.sqrt(np.clip(ear_r**2 - s**2, 0, None)), 0.0)
        acc += np.exp(k * rr)
    r = np.log(acc) / k
    return [(float(a), float(b)) for a, b in zip(r * np.cos(th), r * np.sin(th))]


def hand_outline(length=6.25, tail=1.75, lunette_at=LUNETTE_AT):
    """The arm, lying along +x from its pivot: boss, tapering shaft, an open ring to sight a
    star through, a small spear head, and a counterweight on the tail."""
    xs = np.linspace(-tail - 0.36, length, 900)

    def disc(c, r):
        return np.sqrt(np.clip(r * r - (xs - c) ** 2, 0, None))

    shaft = np.interp(
        xs, [-tail, 0, length - 0.75, length - 0.55], [0.075, 0.14, 0.05, 0.0], left=0.0
    )
    head = 0.15 * np.clip(1 - np.abs(xs - (length - 0.46)) / 0.46, 0, None) ** 0.9
    parts = [shaft, disc(0, 0.56), disc(lunette_at, 0.46), disc(-tail, 0.34), head]
    w = sum(np.clip(p, 0, None) ** 5 for p in parts) ** 0.2
    w[0] = 0.0
    w[-1] = 0.0
    top = [(float(x), float(v)) for x, v in zip(xs, w)]
    bot = [(float(x), -float(v)) for x, v in zip(xs[-2:0:-1], w[-2:0:-1])]
    return top + bot, circle(lunette_at, 0, 0.30, 64)


def music_instrument(cx, cy, mats, years=tuple(range(2008, 2027)), arm_deg=118.0):
    """The Music instrument: a turned brass bezel stepped up from a flange with four screwed
    ears, a knurled bead, an engraved year scale, an inner bead, a domed glass, and under it a
    recessed dark dial with a blued steel arm. The dial is left empty for vector stars.

    Returns where the dial and the arm's sighting ring are, so that an overlay can be laid on
    them, and what the instrument presses into the leather.
    """
    R_FL, R_BODY, R_KN_IN, R_CH_IN, R_GLASS, R_DIAL = 9.40, 8.90, 8.36, 7.04, 6.78, 6.46
    parts = []

    def seat(r):
        return 0.60 + 0.145 * (R_KN_IN - r)

    ears = (45, 135, 225, 315)
    ear_c, ear_r = 9.52, 0.80
    fl = [flange_outline(R_FL, ear_c, ear_r, ears), circle(0, 0, 8.6, 360)]
    fl += [
        circle(9.66 * math.cos(math.radians(a)), 9.66 * math.sin(math.radians(a)), 0.31, 40)
        for a in ears
    ]
    parts.append(plate("ring_flange", fl, 0.05, 0.05, mat=mats["brass_turned"]))
    parts[-1].location = (0, 0, 0.02)

    body = [
        (R_BODY, -0.20, 0),
        (R_BODY, 0.30, 0.035),
        (R_KN_IN, 0.30, 0.02),
        (R_KN_IN, 0.60, 0.03),
        (R_CH_IN, seat(R_CH_IN), 0.01),
        (R_CH_IN, 0.98, 0.0),
    ]
    body += [(r, z, 0) for r, z in arc(R_CH_IN - 0.125, 0.98, 0.125, 0, 180, 13)][1:]
    body += [
        (6.79, 0.74, 0.01),
        (6.70, 0.74, 0.02),
        (6.70, 0.63, 0.03),
        (R_DIAL, -0.10, 0.0),
        (R_DIAL, -0.20, 0),
    ]
    prof = round_poly([(a, b) for a, b, _ in body], [c for _, _, c in body], seg=4)
    parts.append(lathe("ring_body", prof, seg=512, mat=mats["brass_bezel"]))

    # the knurled bead
    kc, kz, ka = (R_BODY + R_KN_IN) / 2, 0.325, 0.255
    bead = arc(kc, kz, ka, -12, 192, 25) + [(R_KN_IN + 0.02, 0.15), (R_BODY - 0.02, 0.15)]
    teeth = 300

    def knurl(R, Z, th, idx):
        on = idx < 25
        wgt = np.where(on, np.sin(np.clip(idx / 24.0, 0, 1) * math.pi) ** 0.5, 0.0)
        tri = np.abs(2 * ((th * teeth / (2 * math.pi)) % 1.0) - 1)
        gr = np.clip((tri - 0.22) / 0.62, 0, 1)
        f = 1 - (0.042 / ka) * gr * wgt
        return kc + (R - kc) * np.where(on, f, 1.0), kz + (Z - kz) * np.where(on, f, 1.0)

    parts.append(
        lathe("ring_knurl", bead, seg=teeth * 8, mat=mats["brass_knurl"], disp=knurl, sharp_deg=30)
    )

    fill = plate(
        "ring_scale_fill",
        [circle(0, 0, R_KN_IN - 0.03, 360), circle(0, 0, R_CH_IN + 0.01, 360)],
        0.003,
        0.0,
        mat=mats["fill"],
    )
    geo.deform(
        fill,
        lambda co: np.column_stack(
            [co[:, 0], co[:, 1], co[:, 2] + seat(np.hypot(co[:, 0], co[:, 1])) + 0.006]
        ),
    )
    parts.append(fill)
    parts.append(
        chapter_ring(years, R_CH_IN + 0.045, R_KN_IN - 0.05, seat, mats["brass_scale"], mats["cut"])
    )

    # dial, its gilt line, the glass
    parts.append(
        lathe(
            "ring_dial",
            [(0.003, -0.10), (6.6, -0.10), (6.6, -0.19), (0.003, -0.19)],
            seg=256,
            mat=mats["enamel"],
        )
    )
    parts.append(
        lathe(
            "ring_dial_line",
            [(6.10, -0.10), (6.155, -0.10), (6.155, -0.094), (6.10, -0.094)],
            seg=360,
            mat=mats["gilt"],
        )
    )
    a, sag, tk, ze = R_GLASS, 0.38, 0.22, 0.74
    rs = np.concatenate([np.linspace(0.003, a - 0.06, 40)])
    lens = [(r, ze + tk + sag * (1 - (r / a) ** 2)) for r in rs]
    lens += [(a, ze + tk - 0.05), (a, ze)]
    lens += [(r, ze + sag * (1 - (r / a) ** 2) * 0.98) for r in rs[::-1]]
    parts.append(lathe("ring_glass", lens, seg=256, mat=mats["glass"], sharp_deg=60))

    # the arm and its hub
    hand, hole = hand_outline()
    ar = math.radians(arm_deg)
    parts.append(
        plate(
            "ring_arm",
            [hand, hole],
            0.02,
            0.028,
            bres=2,
            mat=mats["blued"],
            loc=(0, 0, 0.30),
            rot=ar,
        )
    )
    hub = [
        (0.003, 0.34, 0),
        (0.36, 0.34, 0),
        (0.36, 0.40, 0.025),
        (0.27, 0.44, 0.02),
        (0.25, 0.50, 0.03),
        (0.003, 0.53, 0),
    ]
    parts.append(
        lathe(
            "ring_hub",
            round_poly([(p, q) for p, q, _ in hub], [c for _, _, c in hub], 3),
            seg=64,
            mat=mats["brass_turned"],
        )
    )
    parts.append(screw("ring_hub_screw", 0.15, (0, 0, 0.525), 0.6, mats["steel_screw"]))
    rnd = np.random.default_rng(7)
    for i, a_ in enumerate(ears):
        parts.append(
            screw(
                "ring_ear_screw%d" % i,
                0.27,
                (9.66 * math.cos(math.radians(a_)), 9.66 * math.sin(math.radians(a_)), 0.12 - 0.03),
                rnd.uniform(0, math.pi),
                mats["brass_screw"],
            )
        )
    for p in parts:
        p.location.x += cx
        p.location.y += cy
    return {
        "center": (cx, cy),
        "dial_r": R_DIAL,
        "arm_deg": arm_deg,
        "lunette_cm": LUNETTE_AT,
        # the flange presses the leather down; inside the body the desk is cut away for the dial
        "pressers": [
            ("circle", cx, cy, R_FL - 0.15, 0.09, 0.75),
            ("circle", cx, cy, R_BODY - 0.6, 0.7, 0.25),
        ],
    }


# ---------------------------------------------------------------- drawers


def board(
    name, x0, x1, y0, y1, z_top, thick, mat, along="x", r=0.06, seed=0, pith=(14.0, 5.0), tilt=0.0
):
    """A plain board with softened edges and its grain along x or y."""
    w, h = x1 - x0, y1 - y0
    ob = plate(
        name,
        [rrect(w - 2 * r, h - 2 * r, 0.02, 2)],
        thick / 2 - r,
        r,
        bres=3,
        mat=mat,
        loc=((x0 + x1) / 2, (y0 + y1) / 2, z_top - thick / 2),
    )
    return set_grain(ob, along, seed, pith=pith, tilt=tilt)


def knob(name, cx, cy, z, mat):
    """A turned brass drawer knob on its rose, seen end on: rings of steps round a button."""
    p = [
        (0.003, 0.0, 0),
        (1.12, 0.0, 0),
        (1.12, 0.09, 0.04),
        (0.95, 0.13, 0.03),
        (0.90, 0.20, 0.03),
        (0.74, 0.20, 0.03),
        (0.50, 0.30, 0.10),
        (0.40, 0.60, 0.20),
        (0.40, 1.10, 0.25),
        (0.86, 1.50, 0.10),
        (0.90, 1.66, 0.08),
        (0.80, 1.77, 0.05),
        (0.62, 1.81, 0.02),
        (0.60, 1.745, 0.015),
        (0.52, 1.745, 0.015),
        (0.50, 1.83, 0.02),
        (0.25, 1.87, 0.03),
        (0.22, 1.93, 0.03),
        (0.003, 1.96, 0),
    ]
    prof = round_poly([(a, b) for a, b, _ in p], [c for _, _, c in p], seg=4)
    return lathe(name, prof, seg=128, mat=mat, loc=(cx, cy, z))


def label_holder(name, cx, cy, z, mats, w=5.3, h=2.1):
    """A brass card frame with a screwed ear at each end, and the card behind it."""
    hw, hh, er = w / 2, h / 2, 0.52
    p = [(-hw, -hh, 0.14), (hw, -hh, 0.14), (hw, -er, 0.07)]
    p += [(x, y, 0) for x, y in arc(hw + 0.12, 0, er, -76, 76, 15)]
    p += [(hw, er, 0.07), (hw, hh, 0.14), (-hw, hh, 0.14), (-hw, er, 0.07)]
    p += [(x, y, 0) for x, y in arc(-hw - 0.12, 0, er, 104, 256, 15)]
    p += [(-hw, -er, 0.07)]
    outline = round_poly([(a, b) for a, b, _ in p], [c for _, _, c in p], seg=5)
    sx = hw + 0.26
    outs = [
        outline,
        rrect(w - 0.95, h - 0.68, 0.07, 4),
        circle(-sx, 0, 0.165, 32),
        circle(sx, 0, 0.165, 32),
    ]
    card = plate(
        name + "_card",
        [rrect(w - 0.5, h - 0.3, 0.03, 2)],
        0.012,
        0.0,
        mat=mats["paper"],
        loc=(cx, cy, z + 0.014),
    )
    fr = plate(name, outs, 0.02, 0.09, mat=mats["brass_label"], loc=(cx, cy, z + 0.03 + 0.11))
    rnd = np.random.default_rng(int(cx * 13))
    for i, px in enumerate((-sx, sx)):
        screw(
            name + "_pin%d" % i,
            0.14,
            (cx + px, cy, z + 0.03 + 0.22 - 0.03),
            rnd.uniform(0, math.pi),
            mats["brass_screw"],
        )
    return fr, card


def peg(name, cx, cy, z, mat, r=0.27, seed=0):
    """The end of a draw-bore peg: end grain, a hair proud of the face."""
    ob = lathe(
        name,
        [(0.003, 0.03), (r - 0.04, 0.03), (r, 0.0), (r, -0.3), (0.003, -0.3)],
        seg=40,
        mat=mat,
        loc=(cx, cy, z),
    )
    return set_grain(ob, "z", seed, pith=(0.4, 0.3))


def drawer_bank(x_left, y_top, drawers, mats, z_face=-1.30, x_end=62.0, y_bottom=-2.0, knob_y=3.3):
    """The front below the top: a rail, stiles between the drawers, and the drawer fronts set a
    little back in their openings, each with knobs and a label holder.

    `drawers` is a list of (x0, x1) spans; stiles fill what lies between them.
    """
    made = []
    made.append(
        board(
            "drawer_rail",
            x_left,
            x_end,
            y_top - 0.95,
            y_top + 0.5,
            z_face,
            1.0,
            mats["wood_carcass"],
            "x",
            seed=21,
        )
    )
    edges = [x_left] + [v for d in drawers for v in d] + [x_end]
    for i in range(0, len(edges) - 1, 2):
        a, b_ = edges[i], edges[i + 1]
        if b_ - a > 0.3:
            made.append(
                board(
                    "stile%d" % i,
                    a,
                    b_ - 0.12 if i < len(edges) - 2 else b_,
                    y_bottom,
                    y_top - 0.95,
                    z_face,
                    1.0,
                    mats["wood_carcass"],
                    "y",
                    seed=30 + i,
                    pith=(-15.0, 4.0),
                )
            )
            made.append(
                peg(
                    "peg%d" % i,
                    (a + b_ - 0.12) / 2,
                    y_top - 1.75,
                    z_face,
                    mats["wood_carcass"],
                    seed=50 + i,
                )
            )
    for i, (a, b_) in enumerate(drawers):
        zt = z_face - 0.08
        made.append(
            board(
                "drawer%d" % i,
                a,
                b_ - 0.12,
                y_bottom + 0.4,
                y_top - 0.95 - 0.12,
                zt,
                1.2,
                mats["wood_drawer"],
                "x",
                r=0.13,
                seed=40 + i,
                pith=(5.5, 6.0),
                tilt=0.02,
            )
        )
        cxm = (a + b_ - 0.12) / 2
        for j, kx in enumerate((a + 4.5, b_ - 0.12 - 4.5)):
            made.append(knob("knob%d_%d" % (i, j), kx, knob_y, zt, mats["brass_knob"]))
        made += list(label_holder("label%d" % i, cxm, knob_y, zt, mats))
    cav = geo.mesh_from_grid(
        "cavity",
        np.array(
            [
                [[x_left - 1, y_bottom - 1, z_face - 1.25], [x_left - 1, y_top + 1, z_face - 1.25]],
                [[x_end + 1, y_bottom - 1, z_face - 1.25], [x_end + 1, y_top + 1, z_face - 1.25]],
            ],
            dtype=float,
        ),
    )
    cav.materials.append(mats["fill"])
    made.append(geo.link(bpy.data.objects.new("cavity", cav)))
    return made
