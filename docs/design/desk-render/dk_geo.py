"""Geometry helpers for the desk: lathes, bevelled plates from outlines, mitred rails, screws.

Units are centimetres. Everything is built as final mesh geometry (no modifiers), so a
part can be made, placed and given its texture coordinates in one call.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry

FONT_CACHE = {}


def link(ob):
    """Put an object into the scene."""
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------- 2D outline helpers


def arc(cx, cy, r, a0, a1, n):
    """Points on a circular arc; angles in degrees, both ends included."""
    return [
        (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
        for a in np.linspace(a0, a1, n)
    ]


def circle(cx, cy, r, n=96):
    """A closed circle outline."""
    return [
        (cx + r * math.cos(t), cy + r * math.sin(t))
        for t in np.linspace(0, 2 * math.pi, n, endpoint=False)
    ]


def round_poly(pts, radius, seg=4):
    """Round every corner of a closed polygon; radius is one number or one per corner."""
    n = len(pts)
    radii = radius if hasattr(radius, "__len__") else [radius] * n
    out = []
    for i in range(n):
        p = Vector(pts[i])
        a = Vector(pts[i - 1])
        b = Vector(pts[(i + 1) % n])
        r = radii[i]
        da, db = (a - p), (b - p)
        la, lb = da.length, db.length
        if r <= 0 or la < 1e-9 or lb < 1e-9:
            out.append(tuple(p))
            continue
        da /= la
        db /= lb
        cosang = max(-1.0, min(1.0, da.dot(db)))
        ang = math.acos(cosang)
        if ang > math.pi - 1e-3:
            out.append(tuple(p))
            continue
        t = min(r / math.tan(ang / 2), 0.45 * la, 0.45 * lb)
        rr = t * math.tan(ang / 2)
        bis = (da + db).normalized()
        c = p + bis * (rr / math.sin(ang / 2))
        s, e = p + da * t, p + db * t
        a0 = math.atan2(s.y - c.y, s.x - c.x)
        a1 = math.atan2(e.y - c.y, e.x - c.x)
        d = a1 - a0
        while d > math.pi:
            d -= 2 * math.pi
        while d < -math.pi:
            d += 2 * math.pi
        for k in range(seg + 1):
            aa = a0 + d * k / seg
            out.append((c.x + rr * math.cos(aa), c.y + rr * math.sin(aa)))
    return out


def rrect(w, h, r, seg=6):
    """A rounded rectangle outline centred on the origin."""
    return round_poly([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, seg)


def xform(pts, rot=0.0, dx=0.0, dy=0.0):
    """Rotate (radians) and move an outline."""
    c, s = math.cos(rot), math.sin(rot)
    return [(x * c - y * s + dx, x * s + y * c + dy) for x, y in pts]


def glyph_outlines(text, font_path, size, res=5):
    """Outlines of a line of text as closed polylines, centred on their bounding box."""
    key = (text, font_path, size, res)
    if key in FONT_CACHE:
        return FONT_CACHE[key]
    fc = bpy.data.curves.new("tmpfont", "FONT")
    fc.body = text
    fc.size = size
    fc.font = bpy.data.fonts.load(font_path, check_existing=True)
    ob = link(bpy.data.objects.new("tmpfont", fc))
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target="CURVE")
    outs = []
    for sp in ob.data.splines:
        pts = []
        if sp.type == "BEZIER":
            bp = sp.bezier_points
            n = len(bp)
            for i in range(n):
                a, b = bp[i], bp[(i + 1) % n]
                straight = (a.handle_right - a.co).length < 1e-6 and (
                    b.handle_left - b.co
                ).length < 1e-6
                seg = (
                    [a.co, b.co]
                    if straight
                    else geometry.interpolate_bezier(
                        a.co, a.handle_right, b.handle_left, b.co, res + 1
                    )
                )
                pts += [(p.x, p.y) for p in seg[:-1]]
        else:
            pts = [(p.co.x, p.co.y) for p in sp.points]
        clean = []
        for p in pts:
            if not clean or (abs(p[0] - clean[-1][0]) + abs(p[1] - clean[-1][1])) > 1e-5:
                clean.append(p)
        if len(clean) > 2:
            outs.append(clean)
    data = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(data)
    allp = np.array([p for o in outs for p in o])
    cx = (allp[:, 0].min() + allp[:, 0].max()) / 2
    cy = (allp[:, 1].min() + allp[:, 1].max()) / 2
    outs = [[(x - cx, y - cy) for x, y in o] for o in outs]
    FONT_CACHE[key] = outs
    return outs


# ---------------------------------------------------------------- meshes


def finish(me, sharp_deg=32.0):
    """Smooth-shade a mesh, keeping edges steeper than sharp_deg crisp."""
    n = len(me.polygons)
    me.polygons.foreach_set("use_smooth", np.ones(n, dtype=bool))
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    me.update()
    return me


def mesh_from_grid(name, P, wrap_u=False, wrap_v=False, flip=False):
    """A quad mesh over an [nu, nv, 3] array of points."""
    nu, nv = P.shape[:2]
    iu = np.arange(nu if wrap_u else nu - 1)
    iv = np.arange(nv if wrap_v else nv - 1)
    U, V = np.meshgrid(iu, iv, indexing="ij")
    U1 = (U + 1) % nu
    V1 = (V + 1) % nv
    quads = np.stack([U * nv + V, U1 * nv + V, U1 * nv + V1, U * nv + V1], -1).reshape(-1, 4)
    if flip:
        quads = quads[:, ::-1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(nu * nv)
    me.vertices.foreach_set("co", np.ascontiguousarray(P, dtype=np.float32).ravel())
    me.loops.add(quads.size)
    me.loops.foreach_set("vertex_index", np.ascontiguousarray(quads, dtype=np.int32).ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    return me


def poly_area(prof):
    """Signed area of a closed 2D polygon."""
    p = np.asarray(prof)
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def lathe(name, prof, seg=256, mat=None, loc=(0, 0, 0), disp=None, sharp_deg=32.0):
    """Turn a closed (r, z) profile around the object's Z axis.

    disp(R, Z, theta, index) may return displaced (R, Z) arrays, which is how knurling is cut.
    """
    prof = np.asarray(prof, dtype=float)
    th = np.linspace(0, 2 * math.pi, seg, endpoint=False)[None, :]
    R = np.repeat(prof[:, 0][:, None], seg, 1)
    Z = np.repeat(prof[:, 1][:, None], seg, 1)
    if disp is not None:
        R, Z = disp(R, Z, th, np.arange(len(prof))[:, None])
    P = np.stack([R * np.cos(th), R * np.sin(th), Z], -1)
    # outward normals: a counter-clockwise (r, z) profile needs the flipped winding
    me = mesh_from_grid(name, P, wrap_u=True, wrap_v=True, flip=poly_area(prof) > 0)
    finish(me, sharp_deg)
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    if mat:
        me.materials.append(mat)
    return ob


def plate(
    name,
    outlines,
    half,
    bevel,
    bres=0,
    mat=None,
    loc=(0, 0, 0),
    rot=0.0,
    sharp_deg=28.0,
    engrave=None,
):
    """A plate cut from 2D outlines, with its top and bottom edges bevelled.

    The first outline is the shape; outlines lying inside another are cut out as holes and get
    the same bevel, so a narrow hole becomes a V groove and a round one a countersink: this is
    how lettering and ticks are engraved without booleans. `half` is the half thickness of the
    straight part, `bevel` the chamfer; the top face lies at z = loc.z + half + bevel and carries
    the outlines exactly as given. `engrave` = (material, where(x, y) -> mask) gives the sloping
    faces that lie where the mask is true a second material: the blackening of engraved lines.
    """
    cu = bpy.data.curves.new(name + "_cu", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = half
    cu.bevel_depth = bevel
    cu.bevel_resolution = bres
    for pts in outlines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        co = np.zeros((len(pts), 4), dtype=np.float32)
        co[:, :2] = pts
        co[:, 3] = 1
        sp.points.foreach_set("co", co.ravel())
        sp.use_cyclic_u = True
    tmp = link(bpy.data.objects.new(name + "_cu", cu))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.name = name
    me.materials.clear()
    finish(me, sharp_deg)
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = (0, 0, rot)
    if mat:
        me.materials.append(mat)
    if engrave:
        emat, where = engrave
        me.materials.append(emat)
        n = len(me.polygons)
        nrm = np.zeros(n * 3, dtype=np.float32)
        me.polygons.foreach_get("normal", nrm)
        cen = np.zeros(n * 3, dtype=np.float32)
        me.polygons.foreach_get("center", cen)
        nrm = nrm.reshape(-1, 3)
        cen = cen.reshape(-1, 3)
        cut = (np.abs(nrm[:, 2]) < 0.93) & where(cen[:, 0], cen[:, 1])
        me.polygons.foreach_set("material_index", cut.astype(np.int32))
    return ob


def deform(ob, fn):
    """Move an object's vertices with fn(co[n,3]) -> co[n,3]."""
    me = ob.data
    co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = fn(co.reshape(-1, 3))
    me.vertices.foreach_set("co", np.ascontiguousarray(co, dtype=np.float32).ravel())
    me.update()


def rail(name, prof, origin, direction, length, inward=1, mat=None, gap=0.006):
    """A moulded board: the (u, z) profile run along a line, mitred at 45 degrees where it starts.

    u is measured from the outer edge toward the inside of the frame; `direction` is the unit
    vector of the run and `inward` (+1 or -1) says on which side of it the inside lies. `gap` is
    half the hairline left open at a mitre.
    """
    d = Vector((direction[0], direction[1], 0)).normalized()
    inn = Vector((-d.y, d.x, 0)) * inward
    o = Vector((origin[0], origin[1], 0))
    bm = bmesh.new()
    ring0, ring1 = [], []
    for u, z in prof:
        ring0.append(bm.verts.new(o + d * (u + gap) + inn * u + Vector((0, 0, z))))
        ring1.append(bm.verts.new(o + d * length + inn * u + Vector((0, 0, z))))
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
    bm.faces.new(ring0)
    bm.faces.new(ring1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    finish(me, 30.0)
    ob = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    return ob


def set_grain(ob, along="x", seed=0, pith=(14.0, 5.0), tilt=0.0, skew_deg=None):
    """Give a wooden part its 3D grain coordinates (attribute 'gcoord', x along the grain).

    The wood shader grows its rings around the x axis of this space, so `pith` (across, depth)
    places the board in the log: far off to the side for straight quarter-sawn grain, straight
    below for the arches of a flat-sawn board. `tilt` leans the log through the board.
    """
    rnd = np.random.default_rng(seed)
    me = ob.data
    co = np.zeros(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    M = np.array(ob.matrix_basis)
    w = co @ M[:3, :3].T + M[:3, 3]
    c = (w.min(0) + w.max(0)) / 2
    p = w - c
    perm = {"x": (0, 1, 2), "y": (1, 0, 2), "z": (2, 0, 1)}[along]
    g = p[:, perm].astype(np.float64)
    a = math.radians(rnd.uniform(-1.6, 1.6) if skew_deg is None else skew_deg)
    gx = g[:, 0] * math.cos(a) - g[:, 1] * math.sin(a)
    gy = g[:, 0] * math.sin(a) + g[:, 1] * math.cos(a)
    g[:, 0], g[:, 1] = gx, gy
    g[:, 2] += tilt * g[:, 0]
    g += np.array(
        [rnd.uniform(-400, 400), pith[0] + rnd.uniform(-1.5, 1.5), pith[1] + rnd.uniform(-0.6, 0.6)]
    )
    at = me.attributes.get("gcoord") or me.attributes.new("gcoord", "FLOAT_VECTOR", "POINT")
    at.data.foreach_set("vector", np.ascontiguousarray(g, dtype=np.float32).ravel())
    # the grain's direction in the world, by which the shader knows a face is end grain
    gd = np.zeros((len(co), 3), dtype=np.float32)
    gd[:, perm[0]] = 1.0
    ad = me.attributes.get("gdir") or me.attributes.new("gdir", "FLOAT_VECTOR", "POINT")
    ad.data.foreach_set("vector", gd.ravel())
    return ob


def screw_mesh(name, r, dome=0.06, slot_w=None, slot_d=None, body=0.12, seg=48):
    """An oval-head slotted screw: head top at z = dome, rim at z = 0."""
    slot_w = slot_w or r * 0.26
    slot_d = slot_d or r * 0.42
    prof = [(0.003, -body)]
    prof += [(r - 0.012, -body)]
    prof += arc(r - 0.014, -0.004, 0.014, -60, 30, 4)
    for t in np.linspace(0.0, 1.0, 10)[1:]:
        rr = (r - 0.004) * (1 - t) + 0.003 * t
        prof.append((rr, dome * (1 - (rr / r) ** 2)))
    ob = lathe(name + "_head", prof, seg=seg)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * r * 2.4, v.co.y * slot_w, v.co.z * 1.0 + 0.5 + dome - slot_d))
    cme = bpy.data.meshes.new(name + "_cut")
    bm.to_mesh(cme)
    bm.free()
    cut = link(bpy.data.objects.new(name + "_cut", cme))
    mod = ob.modifiers.new("slot", "BOOLEAN")
    mod.object = cut
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.objects.remove(cut)
    bpy.data.meshes.remove(old)
    bpy.data.meshes.remove(cme)
    me.name = name
    me.materials.clear()  # the boolean leaves an empty slot behind
    finish(me, 35.0)
    return me


def place(name, me, loc, rot=0.0):
    """An object sharing mesh data, placed and turned about Z."""
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = (0, 0, rot)
    return ob
