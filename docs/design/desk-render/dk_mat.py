"""Procedural materials and the lighting room for the desk. No image files are downloaded;
the only image used is the leather's tooling pattern, which dk_parts draws itself."""

import math

import bpy
from mathutils import Vector


class G:
    """A thin wrapper that makes a node tree read like arithmetic."""

    def __init__(self, tree):
        """Wrap a node tree."""
        self.t = tree
        self.N = tree.nodes
        self.L = tree.links

    def new(self, typ, **kw):
        """Add a node and set its properties."""
        n = self.N.new(typ)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def set(self, sock, v):
        """Feed an input socket from another socket, a number or a tuple."""
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        elif hasattr(v, "__len__"):
            dv = sock.default_value
            sock.default_value = (
                tuple(v) + (1.0,) * (len(dv) - len(v)) if len(dv) > len(v) else tuple(v)[: len(dv)]
            )
        else:
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        """A Math node; the operands may be sockets or numbers."""
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        if c is not None:
            self.set(n.inputs[2], c)
        return n.outputs[0]

    def add(self, a, b):
        """A + b."""
        return self.math("ADD", a, b)

    def sub(self, a, b):
        """A - b."""
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        """A * b."""
        return self.math("MULTIPLY", a, b)

    def madd(self, a, b, c):
        """A * b + c."""
        return self.math("MULTIPLY_ADD", a, b, c)

    def clamp01(self, a):
        """A, held between 0 and 1."""
        return self.math("ADD", a, 0.0, clamp=True)

    def vmath(self, op, a, b=None, scale=None):
        """A Vector Math node, returning its vector or, for a dot product or length, its value."""
        n = self.new("ShaderNodeVectorMath", operation=op)
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        if scale is not None:
            self.set(n.inputs[3], scale)
        return n.outputs[1] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def sep(self, v):
        """The x, y and z of a vector."""
        n = self.new("ShaderNodeSeparateXYZ")
        self.set(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z):
        """A vector from three values."""
        n = self.new("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.set(n.inputs[i], v)
        return n.outputs[0]

    def mixc(self, f, a, b, blend="MIX"):
        """Mix two colours."""
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        self.set(n.inputs[0], f)
        self.set(n.inputs[6], a)
        self.set(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, f, a, b):
        """Mix two numbers."""
        n = self.new("ShaderNodeMix", data_type="FLOAT")
        self.set(n.inputs[0], f)
        self.set(n.inputs[2], a)
        self.set(n.inputs[3], b)
        return n.outputs[0]

    def noise(self, vec=None, scale=1.0, detail=2.0, rough=0.5, dim="3D", w=None, lac=2.0):
        """A Noise texture: returns (factor, colour)."""
        n = self.new("ShaderNodeTexNoise", noise_dimensions=dim)
        if vec is not None:
            self.set(n.inputs["Vector"], vec)
        if w is not None:
            self.set(n.inputs["W"], w)
        self.set(n.inputs["Scale"], scale)
        self.set(n.inputs["Detail"], detail)
        self.set(n.inputs["Roughness"], rough)
        self.set(n.inputs["Lacunarity"], lac)
        return n.outputs[0], n.outputs[1]

    def ramp(self, fac, stops, interp="LINEAR"):
        """A colour ramp through (position, colour) stops."""
        n = self.new("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p
            e.color = tuple(c) + (1.0,) if len(c) == 3 else c
        self.set(n.inputs[0], fac)
        return n.outputs[0]

    def mapr(self, v, a, b, c=0.0, d=1.0, smooth=False):
        """Map [a, b] onto [c, d], clamped; `smooth` makes it a smoothstep."""
        n = self.new(
            "ShaderNodeMapRange",
            clamp=True,
            interpolation_type="SMOOTHSTEP" if smooth else "LINEAR",
        )
        self.set(n.inputs[0], v)
        self.set(n.inputs[1], a)
        self.set(n.inputs[2], b)
        self.set(n.inputs[3], c)
        self.set(n.inputs[4], d)
        return n.outputs[0]

    def bump(self, height, strength, distance, normal=None):
        """A normal bent by a height field."""
        n = self.new("ShaderNodeBump")
        self.set(n.inputs["Height"], height)
        self.set(n.inputs["Strength"], strength)
        self.set(n.inputs["Distance"], distance)
        if normal is not None:
            self.set(n.inputs["Normal"], normal)
        return n.outputs[0]

    def ao(self, distance, samples=3):
        """How open a point is to its surroundings: 1 in the open, toward 0 in a recess."""
        n = self.new("ShaderNodeAmbientOcclusion", samples=samples)
        self.set(n.inputs["Distance"], distance)
        return n.outputs["AO"]

    def bevel(self, radius, normal=None, samples=2):
        """A normal that rounds every hard edge by `radius`, as no real edge is perfectly sharp."""
        n = self.new("ShaderNodeBevel", samples=samples)
        self.set(n.inputs["Radius"], radius)
        if normal is not None:
            self.set(n.inputs["Normal"], normal)
        return n.outputs[0]


def new_mat(name):
    """An empty node material: returns (material, G, principled, output)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    g = G(m.node_tree)
    b = next(x for x in g.N if x.type == "BSDF_PRINCIPLED")
    o = next(x for x in g.N if x.type == "OUTPUT_MATERIAL")
    return m, g, b, o


# ---------------------------------------------------------------- wood


def wood(name, ring_freq=4.6, gloss=0.36, tone=1.0, warm=1.0, line_k=0.22, band_k=0.60, coat=0.0):
    """Dark walnut as a solid texture in the 'gcoord' space of dk_geo.set_grain.

    Being solid, it shows long grain on faces along x and end grain on faces across it without
    being told which is which. Tone comes in broad soft bands that follow the growth rings, with
    only a thin darker line at each ring; over that lie straight streaks and short dark pores.
    """
    m, g, b, o = new_mat(name)
    P = g.new("ShaderNodeAttribute", attribute_name="gcoord").outputs["Vector"]
    wn = g.noise(g.vmath("MULTIPLY", P, (0.045, 0.30, 0.30)), 1.0, 2.0)[1]
    Pw = g.vmath(
        "ADD", P, g.vmath("MULTIPLY", g.vmath("SUBTRACT", wn, (0.5, 0.5, 0.5)), (0.0, 1.7, 1.7))
    )
    wn2 = g.noise(g.vmath("MULTIPLY", P, (0.22, 1.1, 1.1)), 1.0, 2.0)[1]
    Pw = g.vmath(
        "ADD", Pw, g.vmath("MULTIPLY", g.vmath("SUBTRACT", wn2, (0.5, 0.5, 0.5)), (0.0, 0.16, 0.16))
    )
    x, y, z = g.sep(Pw)
    rd = g.math("SQRT", g.add(g.mul(y, y), g.mul(z, z)))
    band = g.noise(w=g.mul(rd, 2.0), dim="1D", detail=3.0, rough=0.6)[0]
    rn = g.noise(w=g.mul(rd, 0.7), dim="1D", detail=2.0)[0]
    fr = g.math("FRACT", g.add(g.mul(rd, ring_freq), g.mul(rn, 3.0)))
    line = g.mul(g.math("POWER", fr, 4.0), g.mapr(fr, 0.86, 1.0, 1.0, 0.0, smooth=True))

    s0 = g.noise(g.vmath("MULTIPLY", Pw, (0.03, 0.7, 0.7)), 1.0, 2.0, 0.5)[0]
    s1 = g.noise(g.vmath("MULTIPLY", Pw, (0.10, 4.0, 4.0)), 1.0, 3.0, 0.55)[0]
    s2 = g.noise(g.vmath("MULTIPLY", Pw, (0.35, 17.0, 17.0)), 1.0, 2.0, 0.5)[0]
    s3 = g.noise(g.vmath("MULTIPLY", Pw, (1.3, 60.0, 60.0)), 1.0, 1.0, 0.5)[0]
    v = g.madd(line, -line_k, 0.52)
    v = g.madd(g.sub(band, 0.5), band_k, v)
    v = g.madd(g.sub(s0, 0.5), 0.32, v)
    v = g.madd(g.sub(s1, 0.5), 0.34, v)
    v = g.madd(g.sub(s2, 0.5), 0.20, v)
    v = g.madd(g.sub(s3, 0.5), 0.20, v)
    k = tone
    col = g.ramp(
        v,
        [
            (0.00, (0.0090 * k * warm, 0.0050 * k, 0.0034 * k)),
            (0.32, (0.0235 * k * warm, 0.0128 * k, 0.0080 * k)),
            (0.62, (0.0490 * k * warm, 0.0280 * k, 0.0172 * k)),
            (1.00, (0.0930 * k * warm, 0.0580 * k, 0.0365 * k)),
        ],
    )

    pn = g.noise(g.vmath("MULTIPLY", Pw, (3.2, 27.0, 27.0)), 1.0, 1.0)[0]
    pore = g.mul(g.mapr(pn, 0.60, 0.68, smooth=True), g.mapr(fr, 0.25, 0.75, 1.0, 0.5))
    col = g.mixc(g.mul(pore, 0.72), col, (0.005, 0.0027, 0.002, 1))
    rnd = g.new("ShaderNodeObjectInfo").outputs["Random"]
    col = g.mixc(1.0, col, g.comb(*(g.mapr(rnd, 0, 1, 0.88, 1.10),) * 3), "MULTIPLY")

    # end grain drinks the finish: darker and duller wherever a face looks along the grain
    gdir = g.new("ShaderNodeAttribute", attribute_name="gdir").outputs["Vector"]
    tn = g.new("ShaderNodeNewGeometry").outputs["True Normal"]
    endg = g.mapr(
        g.math("ABSOLUTE", g.vmath("DOT_PRODUCT", tn, gdir)), 0.55, 0.90, 0.0, 1.0, smooth=True
    )
    col = g.mixc(endg, col, g.mixc(1.0, col, (0.42, 0.40, 0.38, 1), "MULTIPLY"))

    ao = g.ao(0.45)
    dirt = g.mapr(ao, 0.25, 0.92, 0.0, 1.0, smooth=True)
    col = g.mixc(dirt, g.mixc(1.0, col, (0.22, 0.20, 0.18, 1), "MULTIPLY"), col)
    rough = g.madd(endg, 0.22, g.madd(g.sub(s1, 0.5), 0.14, gloss))
    rough = g.madd(pore, 0.30, rough)
    rough = g.madd(g.sub(1.0, dirt), 0.25, rough)
    h = g.madd(pore, -1.0, g.madd(s3, 0.30, g.mul(line, -0.35)))
    nrm = g.bump(h, 0.30, 0.006, g.bevel(0.03))
    g.set(b.inputs["Base Color"], col)
    g.set(b.inputs["Roughness"], g.clamp01(rough))
    g.set(b.inputs["Normal"], nrm)
    g.set(b.inputs["Coat Weight"], g.mul(g.mul(g.sub(1.0, pore), g.sub(1.0, endg)), coat))
    g.set(b.inputs["Coat Roughness"], 0.13)
    g.set(b.inputs["Coat Normal"], g.bevel(0.03))
    return m


# ---------------------------------------------------------------- metals


def brass(
    name,
    mode="turned",
    rough=0.24,
    aniso=0.0,
    bevel_r=0.012,
    tarnish=0.5,
    clean=(0.80, 0.57, 0.25),
    dull=(0.46, 0.30, 0.125),
    line_freq=70.0,
    patina_d=0.10,
    wave=0.05,
    crown=None,
):
    """Aged brass. mode 'turned' leaves fine concentric lathe lines about the object's Z axis,
    'brushed' leaves straight lines along the object's X axis, 'cast' leaves neither.
    Recesses collect dark patina (by ambient occlusion); open faces stay bright and uneven.
    `wave` is how far from flat the metal is (cm over a few cm): no worked plate is a mirror, and
    it is this slight waviness that lets a flat face show the room as a moving gradient.
    `crown` = (kx, ky) domes a plate about its own origin by k * distance squared, as hand
    polishing does, so that it runs from bright on the window's side to dark on the other."""
    m, g, b, o = new_mat(name)
    P = g.new("ShaderNodeTexCoord").outputs["Object"]
    x, y, z = g.sep(P)
    if mode == "turned":
        r = g.math("SQRT", g.add(g.mul(x, x), g.mul(y, y)))
        lines = g.noise(w=g.mul(r, line_freq), dim="1D", detail=2.0, rough=0.7)[0]
    elif mode == "brushed":
        lines = g.madd(
            g.noise(g.vmath("MULTIPLY", P, (1.2, 38.0, 38.0)), 1.0, 2.0, 0.7)[0],
            0.6,
            g.mul(g.noise(g.vmath("MULTIPLY", P, (0.5, 11.0, 11.0)), 1.0, 2.0, 0.6)[0], 0.4),
        )
    else:
        lines = g.noise(P, 30.0, 2.0)[0]
    rnd = g.new("ShaderNodeObjectInfo").outputs["Random"]
    Po = g.vmath("ADD", P, g.comb(g.mul(rnd, 37.0), g.mul(rnd, 91.0), 0.0))
    cloud = g.noise(Po, 0.55, 4.0, 0.62)[0]
    spots = g.mapr(g.noise(Po, 3.2, 3.0, 0.6)[0], 0.56, 0.74, smooth=True)
    t = g.clamp01(g.madd(spots, 0.45, g.mapr(cloud, 0.32, 0.72, 0.0, tarnish, smooth=True)))
    col = g.mixc(t, clean + (1,), dull + (1,))
    if mode == "brushed":
        col = g.mixc(g.mapr(lines, 0.35, 0.75, 0.30, 0.0), col, dull + (1,))
    ao = g.ao(patina_d)
    dirt = g.mapr(ao, 0.30, 0.90, 0.0, 1.0, smooth=True)
    col = g.mixc(dirt, (0.050, 0.036, 0.018, 1), col)
    ro = g.madd(t, 0.13, rough)
    ro = g.madd(g.sub(lines, 0.5), 0.22 if mode == "brushed" else 0.10, ro)
    ro = g.madd(g.sub(1.0, dirt), 0.38, ro)
    nrm = g.bevel(bevel_r) if bevel_r else None
    if wave:
        nrm = g.bump(g.noise(Po, 0.21, 1.0)[0], 1.0, wave, nrm)
    if crown:
        nrm = g.bump(g.madd(g.mul(x, x), -crown[0], g.mul(g.mul(y, y), -crown[1])), 1.0, 1.0, nrm)
    nrm = g.bump(lines, 0.06 if mode != "cast" else 0.03, 0.003, nrm)
    g.set(b.inputs["Base Color"], col)
    g.set(b.inputs["Metallic"], g.mapr(dirt, 0.0, 1.0, 0.55, 1.0))
    g.set(b.inputs["Roughness"], g.clamp01(ro))
    g.set(b.inputs["Normal"], nrm)
    if aniso:
        tn = g.new("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
        g.set(b.inputs["Anisotropic"], aniso)
        g.set(b.inputs["Tangent"], tn.outputs[0])
    return m


def blued_steel(name):
    """Heat-blued steel: a deep blue that drifts toward violet along the piece."""
    m, g, b, o = new_mat(name)
    P = g.new("ShaderNodeTexCoord").outputs["Object"]
    n = g.noise(P, 0.35, 2.0)[0]
    col = g.ramp(
        n, [(0.25, (0.050, 0.035, 0.20)), (0.5, (0.030, 0.075, 0.33)), (0.8, (0.045, 0.14, 0.42))]
    )
    g.set(b.inputs["Base Color"], col)
    g.set(b.inputs["Metallic"], 1.0)
    g.set(b.inputs["Roughness"], g.madd(g.noise(P, 6.0, 2.0)[0], 0.10, 0.17))
    g.set(b.inputs["Normal"], g.bevel(0.01))
    return m


def steel(name):
    """Bright steel for small screws."""
    m, g, b, o = new_mat(name)
    g.set(b.inputs["Base Color"], (0.42, 0.40, 0.37, 1))
    g.set(b.inputs["Metallic"], 1.0)
    ao = g.ao(0.05)
    g.set(b.inputs["Roughness"], g.mapr(ao, 0.3, 0.9, 0.7, 0.26))
    return m


def enamel(name, col=(0.0045, 0.011, 0.040)):
    """The dial: dark blue vitreous enamel, almost empty so that vector stars can lie on it."""
    m, g, b, o = new_mat(name)
    P = g.new("ShaderNodeTexCoord").outputs["Object"]
    x, y, z = g.sep(P)
    r = g.math("SQRT", g.add(g.mul(x, x), g.mul(y, y)))
    n = g.noise(P, 0.5, 3.0)[0]
    c = g.mixc(
        g.mapr(r, 0.0, 6.6, 0.0, 1.0), (col[0] * 1.5, col[1] * 1.5, col[2] * 1.45, 1), col + (1,)
    )
    c = g.mixc(g.mul(n, 0.35), c, (col[0] * 0.5, col[1] * 0.6, col[2] * 0.8, 1))
    g.set(b.inputs["Base Color"], c)
    g.set(b.inputs["Roughness"], 0.16)
    g.set(b.inputs["Coat Weight"], 0.6)
    g.set(b.inputs["Coat Roughness"], 0.05)
    g.set(b.inputs["Normal"], g.bump(g.noise(P, 9.0, 2.0)[0], 0.02, 0.01))
    return m


def glass(name):
    """Clear glass that lets light through to what lies under it (no caustics needed)."""
    m, g, b, o = new_mat(name)
    g.set(b.inputs["Base Color"], (1, 1, 1, 1))
    g.set(b.inputs["Roughness"], 0.0)
    g.set(b.inputs["Transmission Weight"], 1.0)
    g.set(b.inputs["IOR"], 1.5)
    tr = g.new("ShaderNodeBsdfTransparent")
    g.set(tr.inputs[0], (0.96, 0.97, 0.96, 1))
    mix = g.new("ShaderNodeMixShader")
    g.L.new(g.new("ShaderNodeLightPath").outputs["Is Shadow Ray"], mix.inputs[0])
    g.L.new(b.outputs[0], mix.inputs[1])
    g.L.new(tr.outputs[0], mix.inputs[2])
    g.L.new(mix.outputs[0], o.inputs["Surface"])
    return m


def paper(name):
    """Aged card for a label holder."""
    m, g, b, o = new_mat(name)
    P = g.new("ShaderNodeTexCoord").outputs["Object"]
    f = g.noise(g.vmath("MULTIPLY", P, (40.0, 9.0, 9.0)), 1.0, 3.0, 0.7)[0]
    blot = g.noise(P, 0.8, 3.0)[0]
    col = g.mixc(g.mul(blot, 0.5), (0.62, 0.53, 0.37, 1), (0.50, 0.40, 0.25, 1))
    col = g.mixc(g.mapr(f, 0.35, 0.75), col, (0.66, 0.58, 0.42, 1))
    g.set(b.inputs["Base Color"], col)
    g.set(b.inputs["Roughness"], 0.85)
    g.set(b.inputs["Normal"], g.bump(f, 0.25, 0.004))
    return m


def dark(name, col=(0.004, 0.003, 0.003), metallic=0.0, rough=0.9):
    """Matt black for cavities and engraving floors; with some metal in it, the blackening that
    engraved lines are filled with."""
    m, g, b, o = new_mat(name)
    g.set(b.inputs["Base Color"], col + (1,))
    g.set(b.inputs["Roughness"], rough)
    g.set(b.inputs["Metallic"], metallic)
    return m


# ---------------------------------------------------------------- leather


def leather(name, tooling_image, col=(0.014, 0.0082, 0.0062), pebble=6.2, relief=0.011):
    """Desk leather: a pebble grain that really displaces the surface, burnished on the crowns,
    with a blind-and-gilt tooled border read from `tooling_image` (R: pressed depth, G: gold)."""
    m, g, b, o = new_mat(name)
    m.displacement_method = "BOTH"
    tc = g.new("ShaderNodeTexCoord")
    P = tc.outputs["Object"]
    warp = g.vmath("SUBTRACT", g.noise(P, 1.3, 2.0)[1], (0.5, 0.5, 0.5))
    Pw = g.vmath("ADD", P, g.vmath("MULTIPLY", warp, (0.22, 0.22, 0.0)))
    Pf = g.vmath("MULTIPLY", Pw, (1.0, 1.0, 0.0))
    ve = g.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    g.set(ve.inputs["Vector"], Pf)
    g.set(ve.inputs["Scale"], pebble)
    g.set(ve.inputs["Randomness"], 1.0)
    vf = g.new("ShaderNodeTexVoronoi", feature="F1")
    g.set(vf.inputs["Vector"], Pf)
    g.set(vf.inputs["Scale"], pebble)
    g.set(vf.inputs["Randomness"], 1.0)
    crown = g.mapr(ve.outputs["Distance"], 0.0, 0.16, smooth=True)
    dome = g.sub(1.0, g.mul(g.mul(vf.outputs["Distance"], vf.outputs["Distance"]), 0.9))
    peb = g.mul(crown, dome)
    v2 = g.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    g.set(v2.inputs["Vector"], Pf)
    g.set(v2.inputs["Scale"], pebble * 0.29)
    g.set(v2.inputs["Randomness"], 1.0)
    crease = g.mapr(v2.outputs["Distance"], 0.0, 0.10, smooth=True)
    fine = g.noise(Pf, 55.0, 2.0, 0.6)[0]

    img = g.new("ShaderNodeTexImage", interpolation="Cubic", extension="EXTEND")
    img.image = tooling_image
    g.L.new(tc.outputs["UV"], img.inputs["Vector"])
    tr, tg, _ = g.sep(img.outputs["Color"])

    flat = g.sub(1.0, g.mul(tr, 0.9))
    h = g.mul(g.madd(crease, 0.35, g.madd(fine, 0.18, g.mul(peb, 1.0))), flat)
    height = g.madd(tr, -0.030, g.mul(h, relief))
    dn = g.new("ShaderNodeDisplacement")
    g.set(dn.inputs["Height"], height)
    g.set(dn.inputs["Midlevel"], 0.0)
    g.set(dn.inputs["Scale"], 1.0)
    g.L.new(dn.outputs[0], o.inputs["Displacement"])

    big = g.noise(P, 0.16, 3.0, 0.6)[0]
    wear = g.mapr(big, 0.35, 0.75, 0.0, 1.0, smooth=True)
    c = g.mixc(wear, col + (1,), (col[0] * 1.75, col[1] * 1.6, col[2] * 1.5, 1))
    c = g.mixc(g.mul(g.sub(1.0, crown), 0.75), c, (col[0] * 0.25, col[1] * 0.25, col[2] * 0.25, 1))
    ro = g.mapr(peb, 0.0, 1.0, 0.66, 0.33)
    ro = g.madd(wear, -0.07, ro)
    ro = g.madd(g.sub(fine, 0.5), 0.10, ro)

    gw = g.mapr(g.noise(P, 2.6, 3.0, 0.65)[0], 0.30, 0.50, smooth=True)
    gw = g.mul(gw, g.mapr(g.noise(P, 26.0, 1.0)[0], 0.25, 0.55, 0.45, 1.0))
    gold = g.mul(tg, gw)
    c = g.mixc(gold, c, (0.86, 0.60, 0.22, 1))
    g.set(b.inputs["Base Color"], c)
    g.set(b.inputs["Metallic"], gold)
    g.set(b.inputs["Roughness"], g.clamp01(g.mixf(gold, ro, 0.36)))
    g.set(b.inputs["Specular IOR Level"], 0.36)
    return m


# ---------------------------------------------------------------- the room


def room(
    scene,
    key_dir=(-0.55, 0.55, 0.90),
    key=16.0,
    box=4.5,
    card=0.6,
    fill=0.20,
    amb=0.03,
    sun=3.0,
    sun_angle_deg=3.0,
    box_az_deg=165.0,
    box_off_deg=10.0,
    backdrop=(0.0103, 0.0086, 0.0075),
):
    """The light: everything is at infinity, so shading does not depend on where a thing stands.

    A tall window (with glazing bars, so that metal has something to reflect) high in the upper
    left is the key; a small sun on its axis gives the shadows a crisp core; a small bright box
    a few degrees off the zenith is what the dome of a glass picks up. The window's half of the
    room is a broad soft card whose edge passes just beyond the zenith: seen from straight above
    every flat face mirrors the zenith, so metal that leans a degree or two toward the window
    brightens and metal that leans away darkens, which is what makes it read as metal. A weak,
    slightly cooler fill card stands
    opposite, and the rest of the room is nearly dark.
    The camera itself sees `backdrop` (linear #1a1715) wherever there is no desk.
    """
    w = bpy.data.worlds.new("room")
    w.use_nodes = True
    scene.world = w
    g = G(w.node_tree)
    for n in list(g.N):
        g.N.remove(n)
    d = g.vmath("NORMALIZE", g.new("ShaderNodeTexCoord").outputs["Generated"])
    up = Vector((0, 0, 1))

    def patch(center, half_w, half_h, soft, bars=(), bar_w=0.0):
        w0 = Vector(center).normalized()
        t1 = up.cross(w0).normalized()
        t2 = w0.cross(t1)
        c = g.vmath("DOT_PRODUCT", d, tuple(w0))
        cc = g.math("MAXIMUM", c, 0.05)
        a = g.math("DIVIDE", g.vmath("DOT_PRODUCT", d, tuple(t1)), cc)
        bb = g.math("DIVIDE", g.vmath("DOT_PRODUCT", d, tuple(t2)), cc)
        mm = g.mul(
            g.mapr(g.math("ABSOLUTE", a), half_w - soft, half_w + soft, 1.0, 0.0, smooth=True),
            g.mapr(g.math("ABSOLUTE", bb), half_h - soft, half_h + soft, 1.0, 0.0, smooth=True),
        )
        mm = g.mul(mm, g.math("GREATER_THAN", c, 0.05))
        for axis, pos in bars:
            q = a if axis == "a" else bb
            mm = g.mul(
                mm,
                g.mapr(
                    g.math("ABSOLUTE", g.sub(q, pos)), bar_w, bar_w + soft, 0.0, 1.0, smooth=True
                ),
            )
        return mm

    kd = Vector(key_dir).normalized()
    win = patch(
        kd,
        0.20,
        0.27,
        0.006,
        bars=(("a", 0.0), ("b", 0.0), ("b", -0.135), ("b", 0.135)),
        bar_w=0.012,
    )
    bo, ba = math.radians(box_off_deg), math.radians(box_az_deg)
    sd = Vector((math.sin(bo) * math.cos(ba), math.sin(bo) * math.sin(ba), math.cos(bo)))
    skyl = patch(sd, 0.021, 0.030, 0.0025, bars=(("a", 0.0), ("b", 0.0)), bar_w=0.0025)
    hd = Vector((kd.x, kd.y, 0)).normalized()
    crd = g.mul(
        g.mapr(g.vmath("DOT_PRODUCT", d, tuple(hd)), -0.10, 0.22, 0.0, 1.0, smooth=True),
        g.mapr(g.sep(d)[2], -0.05, 0.12, 0.0, 1.0, smooth=True),
    )
    fd = Vector((0.55, -0.55, 0.62)).normalized()
    fil = g.mapr(g.vmath("DOT_PRODUCT", d, tuple(fd)), 0.45, 0.90, 0.0, 1.0, smooth=True)
    upz = g.mapr(g.sep(d)[2], -0.2, 0.5, 0.15, 1.0)
    lum_w = g.madd(win, key, g.madd(skyl, box, g.mul(crd, card)))
    lum_c = g.madd(fil, fill, g.mul(upz, amb))
    col = g.vmath(
        "ADD",
        g.vmath("SCALE", (1.0, 0.88, 0.74), scale=lum_w),
        g.vmath("SCALE", (0.86, 0.92, 1.0), scale=lum_c),
    )
    bg = g.new("ShaderNodeBackground")
    g.set(bg.inputs["Color"], col)
    g.set(bg.inputs["Strength"], 1.0)
    cam = g.new("ShaderNodeBackground")
    g.set(cam.inputs["Color"], backdrop + (1,))
    g.set(cam.inputs["Strength"], 1.0)
    mix = g.new("ShaderNodeMixShader")
    g.L.new(g.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs[0])
    g.L.new(bg.outputs[0], mix.inputs[1])
    g.L.new(cam.outputs[0], mix.inputs[2])
    out = g.new("ShaderNodeOutputWorld")
    g.L.new(mix.outputs[0], out.inputs["Surface"])
    try:
        w.cycles.sampling_method = "MANUAL"
        w.cycles.sample_map_resolution = 2048
    except Exception as e:
        print("world sampling:", e)

    if sun > 0:
        L = bpy.data.lights.new("sun", "SUN")
        L.energy = sun
        L.angle = math.radians(sun_angle_deg)
        L.color = (1.0, 0.90, 0.76)
        ob = bpy.data.objects.new("sun", L)
        scene.collection.objects.link(ob)
        ob.rotation_euler = kd.to_track_quat("Z", "Y").to_euler()
    return w
