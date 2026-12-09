"""Bachman house, plot 194, Ga'ash: Blender scene + Cycles renders.

Built from the same plan coordinates as ../index.html (cm, x right, z toward
the garden, y up).  Blender axes: X = x, Y = -z, Z = y, metres, origin at the
middle of the house.

Run:  python3 build_scene.py --views garden_eye,garden_high --res 1600 --samples 128 --tag v01
"""
import argparse, math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix, noise

ap = argparse.ArgumentParser()
ap.add_argument("--views", default="garden_eye")
ap.add_argument("--res", type=int, default=1600)
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--tag", default="v01")
ap.add_argument("--style", default="tuscan_japandi", choices=["tuscan_japandi", "tuscan_nordic", "japandi_organic", "reference"])
ap.add_argument("--no-render", action="store_true")
ap.add_argument("--roof", default="slab", choices=["slab", "tile"])
A = ap.parse_args(sys.argv[1:] if "--" not in sys.argv else sys.argv[sys.argv.index("--") + 1:])
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "renders")

bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene

CX, CZ, FL, HF, FH = 617, 533, 350, 320, 280
def W(x, y, z):  # plan cm -> Blender metres
    return Vector(((x - CX) / 100, -(z - CZ) / 100, y / 100))

# ------------------------------------------------------------------ materials
def node(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        if k in n.inputs: n.inputs[k].default_value = v
        else: setattr(n, k, v)
    return n

def hexc(h, a=1.0):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v / 12.92) if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in c) + (a,)

MATS = {}
def material(name, c1, c2=None, rough=.8, pat="noise", scale=4.0, bump=.15, metal=0.0,
             trans=0.0, sheen=0.0, coat=0.0, rough2=None, extra=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial")
    b = node(nt, "ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if trans:
        b.inputs["Transmission Weight"].default_value = trans; b.inputs["IOR"].default_value = 1.5
    if sheen: b.inputs["Sheen Weight"].default_value = sheen
    if coat: b.inputs["Coat Weight"].default_value = coat
    geo = node(nt, "ShaderNodeNewGeometry"); uv = node(nt, "ShaderNodeTexCoord")
    if c2 is None:
        b.inputs["Base Color"].default_value = hexc(c1); fac = None
    else:
        if pat == "wood":
            t = node(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="X", Scale=scale,
                     Distortion=1.5, Detail=2.0)
            mp = node(nt, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.4, 6, 1)
            nt.links.new(uv.outputs["UV"], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs["Vector"])
            fac = t.outputs["Fac"]
        elif pat == "brick":
            t = node(nt, "ShaderNodeTexBrick", Scale=1.0, **extra)
            t.inputs["Color1"].default_value = (1, 1, 1, 1); t.inputs["Color2"].default_value = (.55, .55, .55, 1)
            t.inputs["Mortar"].default_value = (0, 0, 0, 1)
            nt.links.new(uv.outputs["UV"], t.inputs["Vector"])
            n2 = node(nt, "ShaderNodeTexNoise", Scale=scale, Detail=6.0)
            nt.links.new(geo.outputs["Position"], n2.inputs["Vector"])
            sep = node(nt, "ShaderNodeRGBToBW"); nt.links.new(t.outputs["Color"], sep.inputs[0])
            mx2 = node(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
            nt.links.new(n2.outputs["Fac"], mx2.inputs[0]); mx2.inputs[1].default_value = .35
            nt.links.new(sep.outputs[0], mx2.inputs[2])
            fac = mx2.outputs[0]
            # mortar as bump
            bp = node(nt, "ShaderNodeBump", Strength=bump, Distance=.02)
            nt.links.new(t.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
        elif pat == "voronoi":
            t = node(nt, "ShaderNodeTexVoronoi", Scale=scale)
            nt.links.new(geo.outputs["Position"], t.inputs["Vector"]); fac = t.outputs["Distance"]
        else:
            t = node(nt, "ShaderNodeTexNoise", Scale=scale, Detail=8.0, Roughness=.6)
            nt.links.new(geo.outputs["Position"], t.inputs["Vector"]); fac = t.outputs["Fac"]
        r = node(nt, "ShaderNodeValToRGB")
        r.color_ramp.elements[0].color = hexc(c1); r.color_ramp.elements[1].color = hexc(c2)
        r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .7
        nt.links.new(fac, r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Base Color"])
        if rough2 is not None:
            rr = node(nt, "ShaderNodeMapRange"); rr.inputs[3].default_value = rough; rr.inputs[4].default_value = rough2
            nt.links.new(fac, rr.inputs[0]); nt.links.new(rr.outputs[0], b.inputs["Roughness"])
        if pat != "brick" and bump:
            bn = node(nt, "ShaderNodeTexNoise", Scale=scale * 12, Detail=10.0)
            nt.links.new(geo.outputs["Position"], bn.inputs["Vector"])
            bp = node(nt, "ShaderNodeBump", Strength=bump, Distance=.01)
            nt.links.new(bn.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    MATS[name] = m
    return m

brick = lambda w, h, mort, off=.5: dict(**{"Brick Width": w, "Row Height": h, "Mortar Size": mort,
                                          "offset": off, "Mortar Smooth": .2, "Bias": 0.0})
material("wall", "#e4d8c3", "#efe6d6", .92, scale=3, bump=.25)                     # sand-tone lime plaster
material("concrete", "#b8b0a3", "#cfc8bc", .35, scale=1.5, bump=.03, rough2=.55)    # polished concrete
material("oak", "#c09566", "#d0a87b", .55, pat="wood", scale=2.2, bump=0)           # natural oak
material("woak", "#dcc6a6", "#e6d5bb", .5, pat="wood", scale=2.2, bump=0)           # white-washed oak
material("parq", "#c9a072", "#ddbb91", .45, pat="wood", scale=2.0, bump=0, coat=.2)
material("trav", "#d9c5a0", "#efe3cc", .3, scale=2.5, bump=.05, coat=.3)            # Sahara travertine
material("corten", "#5e2c16", "#9a5228", .65, scale=6, bump=.3, metal=.35, rough2=.85)
material("fab", "#e8e0d2", "#ddd3c2", 1.0, scale=40, bump=.3, sheen=.6)            # linen
material("fab2", "#bba481", "#cbb593", 1.0, scale=40, bump=.3, sheen=.6)
material("glass", "#f4f8f8", None, .02, trans=1.0)
material("pave", "#d8ccb4", "#e6dcc8", .8, pat="brick", scale=3, bump=.6, extra=brick(.6, .6, .006, 0))
material("stone", "#c6b391", "#e3d6bc", .85, pat="brick", scale=4, bump=1.0, extra=brick(.55, .28, .012, .45))
material("tile", "#8e4a2e", "#c0734a", .7, pat="brick", scale=5, bump=1.0, extra=brick(.30, .38, .015, .5))
material("gravel", "#b9aa8c", "#ece3cf", 1.0, pat="voronoi", scale=90, bump=.8)
material("grass", "#5d7a35", "#8fa555", .95, scale=6, bump=.6)
material("lawn", "#6c8a3c", "#9cb45f", .95, scale=8, bump=.6)
material("leaf", "#3e5a26", "#6f8f42", .7, pat="voronoi", scale=18, bump=.9)
material("leaf2", "#4f6c2e", "#86a052", .7, pat="voronoi", scale=18, bump=.9)
material("olive", "#6c7a5c", "#a6b096", .75, pat="voronoi", scale=22, bump=.9)
material("cyp", "#23361e", "#3f5a32", .8, pat="voronoi", scale=25, bump=.9)
material("citrus", "#2f4a1c", "#567a30", .45, pat="voronoi", scale=20, bump=.8)
material("orange", "#e07b1c", None, .4)
material("lav", "#6f7c60", "#93a083", .9, pat="voronoi", scale=40, bump=1.0)
material("rose", "#4e6440", "#7f9468", .9, pat="voronoi", scale=40, bump=1.0)      # rosemary/sage
material("gaura", "#6c8050", "#8ea06a", .9, pat="voronoi", scale=40, bump=1.0)
material("terra", "#a65a38", "#c27a54", .85, scale=8, bump=.2)
material("trunk", "#5a4634", "#8a7660", .9, scale=12, bump=.8)
material("dark", "#2e2b28", None, .35)
material("rug", "#ddd0ba", "#e8ddca", 1.0, scale=60, bump=.4, sheen=.5)
material("white", "#f6f4ef", None, .3)
material("soil", "#5c4a36", "#7a6449", 1.0, scale=20, bump=.6)
material("sage", "#a3ae92", None, .95, sheen=.5)
material("reed", "#bfa071", "#d8bf91", .9, pat="wood", scale=8, bump=0)
material("mesh", "#bfb6a6", None, .9)
material("frame", "#5e2c16", "#9a5228", .65, scale=6, bump=.3, metal=.35, rough2=.85)   # window profiles
material("boards", "#c9b08c", "#dccaa8", .8, pat="brick", scale=3, bump=.5, extra=brick(.14, 4.0, .004, 0))

material("boucle", "#e9e2d5", "#f2ede4", 1.0, scale=260, bump=.9, sheen=.8)
material("linen", "#d6ccbb", "#e2d9ca", 1.0, scale=120, bump=.35, sheen=.7)
material("linen2", "#b9a88e", "#c9b9a0", 1.0, scale=120, bump=.35, sheen=.7)
material("jute", "#a88e66", "#c2a87e", 1.0, pat="voronoi", scale=160, bump=1.0)
material("rattan", "#b08a5a", "#c9a676", .7, pat="brick", scale=40, bump=1.2, extra=brick(.03, .03, .006, .5))
material("ceramic", "#cbbfac", "#dcd2c3", .35, scale=30, bump=.15, coat=.4)
material("ceramic2", "#6e655b", "#857b70", .4, scale=30, bump=.15, coat=.4)
material("agave", "#6f8c88", "#94aba3", .55, scale=20, bump=.2)
material("stipa", "#b9a56c", None, .9)
material("sant", "#9aa08a", "#b2b6a2", .9, pat="voronoi", scale=40, bump=1.0)
material("pomfruit", "#9e2a22", None, .35)
m = bpy.data.materials.new("paper"); nt = m.node_tree; nt.nodes.clear()
_o = node(nt, "ShaderNodeOutputMaterial"); _b = node(nt, "ShaderNodeBsdfPrincipled", Roughness=.9)
_b.inputs["Base Color"].default_value = hexc("#f3ede2"); _b.inputs["Emission Color"].default_value = (1, .72, .42, 1)
_b.inputs["Emission Strength"].default_value = 2.5; nt.links.new(_b.outputs[0], _o.inputs[0]); MATS["paper"] = m

if A.style in ("japandi_organic", "reference"):
    for k in ("wall", "frame", "oak", "woak", "dark"): MATS.pop(k)
    material("wall", "#e2d7c5", "#ece4d6", .95, scale=1.2, bump=.35)                 # mottled limewash
    material("frame", "#2b241e", "#3d342b", .4, scale=6, bump=.05, metal=.6)        # dark bronze
    material("oak", "#b48c64", "#c7a37b", .6, pat="wood", scale=2.4, bump=0)
    material("woak", "#d6c2a4", "#e2d2b8", .55, pat="wood", scale=2.4, bump=0)
    material("dark", "#2a2622", None, .5)
JO = A.style in ("japandi_organic", "reference")
REF = A.style == "reference"
if REF:   # after the client's reference images: warm sand stucco, white slabs, white aluminium, red-leaf trees
    MATS.pop("wall")
    material("wall", "#dcc4a0", "#ead8bb", .95, scale=2.5, bump=.6)                   # warm textured stucco
    material("whitepl", "#f1ece3", "#f8f5ef", .9, scale=3, bump=.15)                  # thin white roof slabs
    material("metalw", "#f2f0ec", None, .35, metal=.4)                                # white powder-coated aluminium
    material("red", "#7a1c14", "#b8352a", .7, pat="voronoi", scale=18, bump=.9)
    material("willow", "#7f8f3a", "#a4b05a", .7, pat="voronoi", scale=18, bump=.9)
    material("jasmine", "#4c6a30", "#6d8a45", .8, pat="voronoi", scale=18, bump=.9)

if A.style == "tuscan_nordic":
    # Tuscan base (stone, terracotta, olive & cypress) + Nordic upper volume: pale vertical timber,
    # near-white lime plaster, thin dark-bronze profiles, lighter oak inside.
    for k in ("wall", "frame", "oak", "woak", "parq", "tile", "boards"): MATS.pop(k)
    material("wall", "#ece7de", "#f5f2ec", .92, scale=3, bump=.2)
    material("frame", "#231f1b", "#3a322a", .4, scale=6, bump=.05, metal=.6)
    material("oak", "#d2b48e", "#e0c8a6", .55, pat="wood", scale=2.2, bump=0)
    material("woak", "#e8dcc8", "#f1e8d9", .5, pat="wood", scale=2.2, bump=0)
    material("parq", "#dcc29e", "#e9d6b6", .45, pat="wood", scale=2.0, bump=0, coat=.2)
    material("tile", "#9a5a3e", "#b98063", .75, pat="brick", scale=5, bump=1.0, extra=brick(.30, .38, .015, .5))
    material("boards", "#a8865e", "#c4a47c", .8, pat="brick", scale=3, bump=1.2, extra=brick(.12, 4.0, .009, 0))
material("far", "#3e5a26", "#6f8f42", .7, pat="voronoi", scale=18, bump=.9)
material("far2", "#4f6c2e", "#86a052", .7, pat="voronoi", scale=18, bump=.9)
material("grassfx", "#55702f", None, 1.0)

# ------------------------------------------------------------------ geometry buckets
class Bucket:
    def __init__(s): s.v, s.f, s.sm = [], [], []
BK = {}
def bucket(layer, m):
    return BK.setdefault((layer, m), Bucket())
LAYER = ["site"]

def add_geo(m, verts, faces, smooth=False, layer=None):
    bk = bucket(layer or LAYER[0], m); o = len(bk.v)
    bk.v.extend(verts); bk.f.extend([tuple(i + o for i in f) for f in faces]); bk.sm.extend([smooth] * len(faces))

CUBE_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def box(x0, z0, x1, z1, y0, y1, m, layer=None):
    a, b = W(min(x0, x1), y0, max(z0, z1)), W(max(x0, x1), y1, min(z0, z1))
    v = [Vector((a.x, a.y, a.z)), Vector((b.x, a.y, a.z)), Vector((b.x, b.y, a.z)), Vector((a.x, b.y, a.z)),
         Vector((a.x, a.y, b.z)), Vector((b.x, a.y, b.z)), Vector((b.x, b.y, b.z)), Vector((a.x, b.y, b.z))]
    add_geo(m, v, CUBE_F, layer=layer)

def from_bm(bm, m, mat_world, disp=0.0, smooth=True, layer=None, seed=0):
    bm.verts.ensure_lookup_table()
    vs = []
    for vt in bm.verts:
        p = mat_world @ vt.co
        if disp:
            n = (mat_world.to_3x3() @ vt.co).normalized() if vt.co.length else Vector((0, 0, 1))
            k = noise.noise(p * 2.2 + Vector((seed, seed * .7, 0)))
            k += .5 * noise.noise(p * 6.0 + Vector((0, seed, seed)))
            p = p + n * disp * k
        vs.append(p)
    add_geo(m, vs, [tuple(v.index for v in f.verts) for f in bm.faces], smooth, layer)
    bm.free()

def cyl(x, z, r, y0, y1, m, seg=28, r2=None, layer=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r / 100, radius2=(r if r2 is None else r2) / 100,
                          depth=(y1 - y0) / 100)
    from_bm(bm, m, Matrix.Translation(W(x, (y0 + y1) / 2, z)), layer=layer)

def ball(x, z, r, y, m, disp=.35, sub=3, layer=None):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r / 100)
    from_bm(bm, m, Matrix.Translation(W(x, y, z)), disp=disp * r / 100, layer=layer, seed=(x * 3 + z) % 97)

import random
random.seed(7)
rnd = random.random
def tree(*a, **k): TREES_LATE.append((a, k))
TREES_LATE = []
# ------------------------------------------------------------------ walls with openings (port of seg())
def seg(L, H, axis, f0, f1, frm, to, ops=()):
    def P(a, b, y0, y1, k, d=0):
        lo, hi = ((f0 + f1) / 2 - d, (f0 + f1) / 2 + d) if d else (f0, f1)
        L.append((a, b, lo, hi, y0, y1, k) if axis == "x" else (lo, hi, a, b, y0, y1, k))
    c = frm
    for o in sorted(ops, key=lambda o: o["a"]):
        a, b = o["a"], o["b"]
        if a > c: P(c, a, 0, H, "w")
        if o["t"] == "door": P(a, b, 220, H, "w")
        else:
            s = o["s"] if o["t"] == "win" else 0; h = o.get("h", 260)
            if s > 0: P(a, b, 0, s, "w")
            P(a, b, s, h, "g", 1.5)
            if h < H: P(a, b, h, H, "w")
            n = max(1, math.ceil((b - a) / 150))
            for i in range(n + 1):
                p = a + (b - a) * i / n; P(max(a, p - 2.5), min(b, p + 2.5), s, h, "f", 3)
            P(a, b, s, s + 5, "f", 3); P(a, b, h - 5, h, "f", 3)
        c = b
    if to > c: P(c, to, 0, H, "w")

def build_walls(L, base, layer):
    for (x0, x1, z0, z1, y0, y1, k) in L:
        box(x0, z0, x1, z1, base + y0, base + y1, {"w": "wall", "g": "glass", "f": "frame"}[k], layer)

D = lambda a, b, t, **k: dict(a=a, b=b, t=t, **k)
def ecyl(x, z, rx, rz, y0, y1, m, seg=48, layer=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=1, radius2=1, depth=(y1 - y0) / 100)
    from_bm(bm, m, Matrix.Translation(W(x, (y0 + y1) / 2, z)) @ Matrix.Diagonal((rx / 100, rz / 100, 1, 1)), smooth=True, layer=layer)
def sofa(x0, z0, x1, z1, back, m="linen", m2="linen", seat=42, bh=80, n=None):
    box(x0 + 5, z0 + 5, x1 - 5, z1 - 5, 0, 10, "dark")                         # recessed plinth
    box(x0, z0, x1, z1, 10, seat - 10, m)                                       # upholstered base
    along_x = back in "ns"; L = (x1 - x0) if along_x else (z1 - z0); n = n or max(1, round(L / 95))
    for i in range(n):
        a, b = i / n, (i + 1) / n
        if along_x:
            xa, xb = x0 + (x1 - x0) * a + 1, x0 + (x1 - x0) * b - 1
            box(xa, z0, xb, z1, seat - 10, seat + 2, m2)
            zb = (z0, z0 + 22) if back == "n" else (z1 - 22, z1)
            box(xa, zb[0], xb, zb[1], seat + 2, bh, m2)
        else:
            za, zb_ = z0 + (z1 - z0) * a + 1, z0 + (z1 - z0) * b - 1
            box(x0, za, x1, zb_, seat - 10, seat + 2, m2)
            xb = (x0, x0 + 22) if back == "w" else (x1 - 22, x1)
            box(xb[0], za, xb[1], zb_, seat + 2, bh, m2)
def chair(cx, cz, face, m="boucle", w=74, seat=40, bh=74, arms=True):
    h = w / 2; box(cx - h, cz - h, cx + h, cz + h, 4, seat, m)
    for (lx, lz) in ((-1, -1), (1, -1), (1, 1), (-1, 1)): cyl(cx + lx * (h - 6), cz + lz * (h - 6), 2.5, 0, 6, "oak", 10)
    t = 16
    bk = {"w": (cx + h - t, cz - h, cx + h, cz + h), "e": (cx - h, cz - h, cx - h + t, cz + h),
          "n": (cx - h, cz + h - t, cx + h, cz + h), "s": (cx - h, cz - h, cx + h, cz - h + t)}[face]
    box(*bk[:2], *bk[2:], seat, bh, m)
    if arms:
        if face in "we": box(cx - h, cz - h, cx + h, cz - h + 12, seat, seat + 20, m); box(cx - h, cz + h - 12, cx + h, cz + h, seat, seat + 20, m)
        else: box(cx - h, cz - h, cx - h + 12, cz + h, seat, seat + 20, m); box(cx + h - 12, cz - h, cx + h, cz + h, seat, seat + 20, m)
def vase(x, z, y, r, h, m="ceramic"):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1)
    from_bm(bm, m, Matrix.Translation(W(x, y + h / 2, z)) @ Matrix.Diagonal((r / 100, r / 100, h / 200, 1)), smooth=True)
# ================= GROUND FLOOR
PG = []; sg = lambda *a: seg(PG, HF, *a)
sg("x", 0, 25, 0, 1235, [D(120, 320, "win", s=150, h=220), D(665, 775, "door"), D(980, 1080, "win", s=100, h=200)])
sg("x", 1041, 1066, 0, 1235, [D(60, 150, "win", s=150, h=210), D(214, 326, "glass"), D(580, 1121, "glass")])
sg("z", 0, 25, 25, 1041, [D(180, 320, "win", s=100, h=220)])
sg("z", 1210, 1235, 25, 1041, [D(650, 1000, "win", s=105, h=220)])
sg("z", 440, 452, 25, 480, [D(380, 465, "door")])
sg("x", 480, 492, 25, 452, [D(70, 150, "door")])
sg("z", 200, 212, 492, 1041)
sg("z", 615, 627, 25, 250)
sg("z", 800, 830, 25, 360)
sg("x", 330, 360, 830, 1210, [D(840, 925, "door")])
sg("z", 1008, 1020, 360, 470, [D(375, 445, "door")])
sg("x", 458, 470, 1008, 1210)
build_walls(PG, 0, "ground")

LAYER[0] = "ground"
box(0, 0, 1235, 1066, -40, 0, "concrete")
box(115, 40, 275, 240, 0, 48, "fab"); box(110, 25, 280, 40, 0, 110, "oak")
box(125, 45, 180, 85, 48, 60, "white"); box(210, 45, 265, 85, 48, 60, "white")
box(60, 30, 105, 75, 0, 50, "oak"); box(285, 30, 330, 75, 0, 50, "oak")
if JO:   # master bedroom dressing
    ecyl(195, 200, 150, 105, 0, 1.2, "jute"); box(116, 185, 274, 228, 48, 53, "linen2")
    box(110, 22, 280, 26, 110, 150, "linen")                                          # upholstered headboard
    for x in (82, 307): ball(x, 52, 13, 72, "paper", disp=0, sub=3); vase(x + 8, 62, 50, 4, 10, "ceramic2")
    box(140, 270, 250, 310, 0, 42, "oak"); vase(160, 290, 42, 7, 20)                  # oak bench at the bed foot
box(200, 420, 440, 480, 0, 240, "woak")
box(150, 560, 200, 690, 0, 85, "oak"); box(150, 560, 200, 690, 85, 89, "trav")
box(150, 710, 200, 760, 0, 42, "white")
box(25, 820, 200, 1041, 0, 4, "trav"); box(25, 818, 150, 822, 4, 210, "glass")
for i in range(10): box(535, 300 - (i + 1) * 24, 612, 300 - i * 24, 0, (i + 1) * 17.5, "oak")
box(452, 25, 612, 60, 0, 175, "oak")
for i in range(10): box(452, 60 + i * 24, 530, 60 + (i + 1) * 24, 0, 175 + (i + 1) * 17.5, "oak")
if REF:   # vertical oak-plank pivot door, long bronze pull, warm wall lights
    for x in range(667, 773, 9): box(x, 26, x + 8.4, 30, 0, 225, "oak")
    box(755, 22, 758, 26, 70, 160, "frame")
    for x in (645, 795): box(x - 4, -8, x + 4, 0, 150, 168, "paper")
else:
    box(667, 28, 720, 30, 0, 215, "corten"); box(720, 28, 773, 30, 0, 215, "corten")
box(850, 30, 1000, 90, 0, 240, "woak")
cyl(1153, 246, 38, 0, 42, "fab2"); box(1120, 270, 1186, 285, 42, 80, "fab2")
box(1150, 380, 1200, 430, 0, 42, "white"); box(1030, 370, 1080, 400, 70, 85, "trav")
box(806, 470, 1210, 545, 0, 240, "woak")
box(1150, 600, 1210, 1030, 0, 86, "woak"); box(1146, 600, 1210, 1030, 86, 90, "trav")
box(1160, 660, 1200, 720, 85, 91, "dark"); box(1160, 860, 1200, 940, 90, 92, "dark")
box(905, 665, 1015, 935, 0, 88, "woak"); box(900, 660, 1020, 940, 88, 92, "trav")
if JO:   # counter stools: oak frame, woven seat, low back
    for z in (715, 800, 885):
        for (dx, dz) in ((-14, -14), (14, -14), (14, 14), (-14, 14)): cyl(865 + dx, z + dz, 1.8, 0, 62, "oak", 10)
        box(847, z - 19, 883, z + 19, 62, 68, "rattan"); box(847, z - 19, 853, z + 19, 68, 88, "oak")
    vase(960, 720, 92, 12, 18, "ceramic"); vase(985, 880, 92, 6, 30, "ceramic2")
else:
    for z in (700, 770, 840, 910): cyl(870, z, 17, 0, 64, "oak", 18)
    for x in (935, 985): cyl(x, 965, 17, 0, 64, "oak", 18)
if JO:
    ecyl(440, 790, 175, 140, 0, 1.2, "jute")                                          # oval jute rug
    sofa(222, 548, 560, 640, "n"); sofa(222, 640, 318, 790, "w", n=2)                 # soft L-sofa, loose cushions
    for (x, z) in ((260, 600), (500, 596)): ball(x, z - 22, 22, 62, "linen2", disp=.08, sub=3)   # throw pillows
    ecyl(445, 800, 62, 44, 0, 34, "trav", 64)                                         # oval travertine table
    ecyl(445, 800, 50, 34, 0, 30, "trav", 64)
    vase(420, 795, 34, 9, 26); vase(468, 810, 34, 6, 14, "ceramic2")
    for z in (735, 880): chair(632, z, "w")                                           # boucle lounge chairs
    cyl(632, 808, 22, 0, 48, "oak", 32)                                                # side table
    vase(632, 808, 48, 5, 30, "ceramic2")
    ball(445, 800, 30, 215, "paper", disp=0, sub=4); cyl(445, 800, .3, 245, HF, "dark", 6)   # paper lantern
    box(347, 1008, 560, 1040, 8, 48, "oak"); box(355, 1012, 552, 1036, 0, 8, "dark")  # floating oak console
    vase(390, 1024, 48, 10, 34); vase(520, 1024, 48, 7, 22, "ceramic2"); box(440, 1012, 490, 1036, 48, 54, "linen2")
    cyl(590, 990, 30, 0, 52, "ceramic", 40, r2=24); tree(590, 990, 55, 190, "olive", "olive", 50, n=6)  # indoor olive
else:
    box(360, 640, 640, 940, 0, 1, "rug")
    box(222, 548, 545, 600, 0, 75, "fab"); box(222, 600, 545, 640, 0, 42, "fab")
    box(222, 600, 262, 760, 0, 75, "fab"); box(262, 640, 355, 760, 0, 42, "fab")
    cyl(427, 801, 48, 0, 38, "oak"); cyl(488, 769, 40, 0, 45, "woak")
    for z in (748, 873): cyl(620, z, 36, 0, 42, "fab2"); box(650, z - 36, 668, z + 36, 0, 78, "fab2")
    box(347, 1005, 560, 1040, 0, 45, "oak"); box(380, 1036, 530, 1040, 95, 175, "dark")
cyl(550, 474, 18, 0, 40, "terra"); ball(550, 474, 30, 75, "leaf")
# pendant lights over the island (warm 2700K)
PEND = [(960, 740), (960, 860)]
for (x, z) in PEND: cyl(x, z, 14, 175, 195, "dark", 24, r2=4); cyl(x, z, .4, 195, HF, "dark", 6)

# ================= FIRST FLOOR (+3.50)
PF = []; sf = lambda *a: seg(PF, FH, *a)
sf("x", 112, 137, 0, 404, [D(110, 260, "win", s=100, h=220)])
sf("x", 0, 25, 440, 627, [D(490, 580, "win", s=140, h=210)])
sf("z", 440, 452, 25, 137)
sf("z", 615, 627, 25, 196)
sf("x", 171, 196, 615, 1235, [D(700, 860, "glass", h=220), D(1030, 1170, "win", s=100, h=220)])
sf("z", 0, 25, 137, 778, [D(520, 600, "win", s=150, h=210)])
sf("z", 1210, 1235, 196, 778, [D(418, 540, "win", s=90, h=220)])
sf("x", 753, 778, 0, 1235, [D(40, 140, "win", s=150, h=210), D(290, 370, "door"), D(410, 780, "glass", h=240), D(1020, 1180, "glass", h=220)])
sf("x", 454, 466, 25, 392, [D(290, 375, "door")])
sf("z", 392, 404, 137, 454)
sf("z", 198, 210, 466, 753, [D(495, 570, "door")])
sf("x", 549, 561, 210, 392, [D(300, 380, "door")])
sf("z", 606, 618, 196, 606, [D(500, 585, "door")])
sf("x", 606, 618, 618, 913)
sf("z", 913, 925, 196, 753, [D(640, 725, "door")])
build_walls(PF, FL, "first")
if A.style == "tuscan_nordic":   # vertical timber cladding on the outer faces of the upper floor, openings kept
    for (x0, x1, z0, z1, y0, y1, k) in PF:
        if k != "w": continue
        if (x0, x1) == (0, 25): box(-3, z0, 0, z1, FL + y0, FL + y1, "boards", "first")
        elif (x0, x1) == (1210, 1235): box(1235, z0, 1238, z1, FL + y0, FL + y1, "boards", "first")
        elif (z0, z1) == (753, 778): box(x0, 778, x1, 781, FL + y0, FL + y1, "boards", "first")
        elif (z0, z1) in ((112, 137), (171, 196)): box(x0, z0 - 3, x1, z0, FL + y0, FL + y1, "boards", "first")

LAYER[0] = "first"
box(0, 0, 452, 1066, HF, FL, "concrete"); box(615, 0, 1235, 1066, HF, FL, "concrete")
box(452, 0, 615, 25, HF, FL, "concrete"); box(452, 454, 615, 1066, HF, FL, "concrete")
# smooth plaster ceiling under the slab (ground floor)
box(25, 25, 452, 1041, HF - 1, HF, "white"); box(615, 25, 1210, 1041, HF - 1, HF, "white"); box(452, 454, 615, 1041, HF - 1, HF, "white")
box(0, 137, 452, 778, FL, FL + 2, "parq"); box(615, 196, 1235, 778, FL, FL + 2, "parq"); box(452, 454, 615, 778, FL, FL + 2, "parq")
box(0, 778, 1235, 1066, FL, FL + 2, "pave"); box(627, 0, 1235, 171, FL, FL + 2, "pave")
box(452, 452, 615, 456, FL, FL + 100, "glass"); box(450, 300, 454, 454, FL, FL + 100, "glass")
box(627, 0, 1235, 12, FL, FL + 100, "wall"); box(1222, 0, 1235, 171, FL, FL + 100, "wall")
box(640, 14, 1215, 48, FL, FL + 55, "concrete")
for x in range(670, 1210, 60): ball(x, 31, 26, FL + 70, "leaf" if x % 120 else "leaf2")
if REF:
    for x in range(14, 1225, 11): box(x, 1058, x + 1.6, 1060, FL, FL + 100, "metalw")
    box(0, 1055, 1235, 1063, FL + 100, FL + 104, "metalw"); box(0, 1056, 1235, 1062, FL + 4, FL + 7, "metalw")
else:
    box(0, 1052, 1235, 1066, FL, FL + 105, "glass"); box(0, 1050, 1235, 1066, FL + 100, FL + 105, "frame")
box(0, 778, 12, 1066, FL, FL + 105, "wall"); box(1223, 778, 1235, 1066, FL, FL + 105, "wall")
box(394, 790, 402, 1040, FL, FL + 200, "woak")
box(15, 886, 192, 1046, FL, FL + 120, "concrete")
for i in range(5): box(211, 890 + i * 30, 265, 915 + i * 30, FL, FL + 20 * (i + 1), "oak")
for x in range(440, 1000, 55): ball(x, 1030, 24, FL + 30, "leaf" if x % 110 else "leaf2")
cyl(1046, 910, 45, FL, FL + 45, "woak")
for z in (822, 982): cyl(1137, z, 34, FL, FL + 40, "fab")
box(25, 145, 225, 265, FL, FL + 48, "sage"); box(25, 145, 40, 265, FL, FL + 100, "oak")
box(300, 145, 392, 205, FL, FL + 75, "oak"); box(339, 286, 392, 454, FL, FL + 240, "woak")
box(40, 425, 150, 452, FL, FL + 45, "oak")
box(705, 210, 905, 330, FL, FL + 48, "fab2"); box(890, 205, 905, 335, FL, FL + 100, "oak")
box(625, 220, 690, 410, FL, FL + 240, "woak"); box(760, 545, 880, 600, FL, FL + 75, "oak")
box(1005, 210, 1205, 330, FL, FL + 48, "fab"); box(1190, 205, 1205, 335, FL, FL + 100, "oak")
box(925, 220, 988, 410, FL, FL + 240, "woak"); box(1060, 650, 1200, 720, FL, FL + 75, "oak")
cyl(1165, 459, 36, FL, FL + 42, "fab2")
if JO:   # kids rooms: rugs, throws, poufs
    for (x, z) in ((125, 290), (805, 400), (1105, 450)): ecyl(x, z, 90, 70, FL, FL + 1.2, "jute")
    for (x0, x1, z0, z1) in ((25, 225, 230, 262), (705, 905, 300, 328), (1005, 1205, 300, 328)): box(x0, z0, x1, z1, FL + 48, FL + 52, "linen2")
    for (x, z) in ((330, 330), (820, 470), (1150, 600)): ball(x, z, 22, FL + 16, "boucle", disp=0, sub=3)
box(15, 480, 60, 560, FL, FL + 85, "oak"); box(15, 480, 60, 560, FL + 85, FL + 89, "trav")
box(25, 575, 65, 615, FL, FL + 42, "white")
box(15, 650, 195, 745, FL, FL + 4, "trav"); box(70, 646, 195, 650, FL + 4, FL + 210, "glass")
box(215, 580, 275, 700, FL, FL + 180, "white"); box(280, 690, 392, 750, FL, FL + 90, "trav")
# ceiling of the first floor (so interiors are closed under the roof)
box(0, 137, 1235, 778, FL + FH, FL + FH + 12, "wall")

LAYER[0] = "pergola"
if REF:   # white aluminium louvre pergola over the whole upper terrace
    for x in (6, 412, 820, 1229): box(x - 5, 1052, x + 5, 1062, FL, FL + 255, "metalw")
    box(-20, 1050, 1255, 1066, FL + 255, FL + 272, "metalw"); box(-20, 778, 1255, 790, FL + 255, FL + 272, "metalw")
    for z in range(796, 1050, 16): box(-20, z, 1255, z + 3, FL + 256, FL + 271, "metalw")
else:
    for x in (412, 820, 1223): box(x - 7, 1048, x + 7, 1062, FL, FL + 245, "oak")
    box(405, 1046, 1230, 1064, FL + 245, FL + 262, "oak")
    box(405, 778, 1230, 790, FL + 245, FL + 262, "oak")
    for x in range(420, 1226, 50): box(x - 4, 782, x + 4, 1066, FL + 262, FL + 274, "woak")

# ================= roof (proposal)
LAYER[0] = "roof"
EV = FL + FH; Z0, Z1, OV = 137, 778, 45
if REF:   # thin flat white slab with a deep overhang, like the reference images
    # mono-pitch roof: low edge toward the entry (north), rising toward the garden, thin white slab
    RZ0, RZ1, RH, RT = 80, 860, 210, 22
    ry = lambda z: EV + 18 + (z - RZ0) / (RZ1 - RZ0) * RH
    add_geo("whitepl", [W(-60, ry(RZ0), RZ0), W(1295, ry(RZ0), RZ0), W(1295, ry(RZ1), RZ1), W(-60, ry(RZ1), RZ1),
                        W(-60, ry(RZ0) + RT, RZ0), W(1295, ry(RZ0) + RT, RZ0), W(1295, ry(RZ1) + RT, RZ1), W(-60, ry(RZ1) + RT, RZ1)], CUBE_F)
    if A.roof == "tile":   # red clay tiles laid on the slab, slab edge left visible as a thin pale fascia
        TT = 7
        add_geo("tile", [W(-55, ry(RZ0) + RT, RZ0 + 4), W(1290, ry(RZ0) + RT, RZ0 + 4), W(1290, ry(RZ1) + RT, RZ1 - 4), W(-55, ry(RZ1) + RT, RZ1 - 4),
                         W(-55, ry(RZ0) + RT + TT, RZ0 + 4), W(1290, ry(RZ0) + RT + TT, RZ0 + 4), W(1290, ry(RZ1) + RT + TT, RZ1 - 4), W(-55, ry(RZ1) + RT + TT, RZ1 - 4)], CUBE_F)
        box(-62, RZ1 - 10, 1297, RZ1 + 2, ry(RZ1) + RT, ry(RZ1) + RT + TT + 5, "tile")   # top cap along the high edge
        box(-62, RZ0 - 6, 1297, RZ0 + 14, ry(RZ0) - 2, ry(RZ0) + RT + TT + 3, "tile")    # eave course on the low edge
        for xe in (-64, 1290):                                                           # verge tiles on both gable ends
            add_geo("tile", [W(xe, ry(RZ0) + RT - 8, RZ0), W(xe + 10, ry(RZ0) + RT - 8, RZ0), W(xe + 10, ry(RZ1) + RT - 8, RZ1), W(xe, ry(RZ1) + RT - 8, RZ1),
                             W(xe, ry(RZ0) + RT + TT + 4, RZ0), W(xe + 10, ry(RZ0) + RT + TT + 4, RZ0), W(xe + 10, ry(RZ1) + RT + TT + 4, RZ1), W(xe, ry(RZ1) + RT + TT + 4, RZ1)], CUBE_F)
    for xw in (0, 1210):   # sloped side walls (plastered infill up to the roof)
        prof = [(137, -14), (778, -14), (778, ry(778) - EV), (137, ry(137) - EV)]
        v = [W(xw - .5, EV + y, z) for (z, y) in prof] + [W(xw + 25.5, EV + y, z) for (z, y) in prof]
        add_geo("wall", v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    box(0, 112, 452, 137, EV, ry(137) + 2, "wall"); box(615, 171, 1235, 196, EV, ry(196) + 2, "wall")
    box(25, 137, 1210, 171, EV, ry(150), "wall")
    # high clerestory band toward the garden, slim dark-bronze mullions
    box(0, 753, 1235, 778, EV, EV + 30, "wall")
    box(25, 764, 1210, 767, EV + 30, ry(753) - 4, "glass")
    for x in range(25, 1211, 148): box(x, 760, x + 5, 771, EV + 30, ry(753), "frame")
    box(25, 760, 1210, 771, EV + 30, EV + 35, "frame")
    box(400, -30, 680, 137, EV + 12, EV + 30, "whitepl")
    box(-40, 1066, 1275, 1115, HF, FL, "whitepl")                                       # slab edge over the living room
    box(600, -95, 840, 0, 236, 252, "whitepl")                                         # entry canopy
else:
    EV = FL + FH; Z0, Z1, OV = 137, 778, 45
    run = (Z1 - Z0) / 2 + OV; ang = math.atan(.62); rise = math.tan(ang) * run; ZM = (Z0 + Z1) / 2
    TH = 14
    for sgn in (-1, 1):
        ze, zr = ZM + sgn * run, ZM
        ye, yr = EV + 8, EV + 8 + rise
        pts = []
        for (y_off) in (0, TH):
            pts += [W(-50, ye + y_off, ze), W(1285, ye + y_off, ze), W(1285, yr + y_off, zr), W(-50, yr + y_off, zr)]
        add_geo("tile", pts, CUBE_F)
        box(-50, ze - 6, 1285, ze + 6, EV - 14, EV + 10, "woak")       # oak fascia
    box(-50, ZM - 12, 1285, ZM + 12, EV + rise + 14, EV + rise + 30, "tile")  # ridge
    gh = math.tan(ang) * (Z1 - Z0) / 2
    for xw in (0, 1210):
        lip = math.tan(ang) * OV + 2
        prof = [(Z0, 0), (Z1, 0), (Z1, lip), (ZM, gh + lip), (Z0, lip)]
        v = [W(xw, EV + y, z) for (z, y) in prof] + [W(xw + 25, EV + y, z) for (z, y) in prof]
        n = len(prof)
        faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        add_geo("boards" if A.style == "tuscan_nordic" else "wall", v, faces)
    box(440, 0, 627, 137, EV, EV + 20, "concrete")

# ================= SITE
LAYER[0] = "site"
box(-6000, -6000, 7000, 7000, -60, -40, "grass")
box(0, 1066, 1235, 1430, -40, -2, "pave")
box(1235, 1041, 1440, 1434, -40, -2, "pave")
for i in range(3): box(600, -270 + i * 90, 840, -180 + i * 90, -40, -40 + (i + 1) * 13, "pave")
for i in range(6): box(670 + (i % 2) * 40, -420 + i * 25, 740 + (i % 2) * 40, -400 + i * 25, -40, -37, "pave")
if JO:
    box(1020, 1140, 1143, 1375, 70, 76, "oak")                                       # solid oak outdoor table
    for z in (1175, 1340): box(1040, z - 4, 1123, z + 4, 0, 70, "oak")                # trestle legs
    for z in (1175, 1257, 1340): chair(975, z, "e", "rattan", w=56, seat=44, bh=80, arms=False); chair(1188, z, "w", "rattan", w=56, seat=44, bh=80, arms=False)
    vase(1081, 1257, 76, 11, 28, "ceramic"); vase(1060, 1220, 76, 5, 16, "ceramic2")
    sofa(290, 1330, 610, 1412, "s", "linen", "linen")                                  # outdoor lounge
    for x in (330, 570): ball(x, 1388, 20, 60, "linen2", disp=.08, sub=3)
    ecyl(450, 1235, 55, 55, 0, 32, "trav", 64)
    for x in (300, 600): chair(x, 1160, "s", "rattan", w=70, seat=36, bh=70)
    for (x, z, r) in ((60, 1095, 30), (125, 1110, 22), (1200, 1095, 26)):
        cyl(x, z, r, -2, r * 1.6, "terra", 28, r2=r * .75)
else:
    box(1015, 1140, 1148, 1375, 0, 75, "oak")
    for z in (1170, 1230, 1290, 1350): box(975, z - 20, 1005, z + 20, 0, 45, "oak"); box(1158, z - 20, 1188, z + 20, 0, 45, "oak")
    cyl(449, 1220, 48, 0, 45, "woak")
    for x in (339, 566): box(x - 40, 1320, x + 40, 1395, 0, 38, "fab"); box(x - 40, 1385, x + 40, 1400, 0, 70, "fab")
box(380, 1072, 530, 1076, 95, 175, "dark")
box(1335, 1041, 1410, 1434, 0, 88, "stone"); box(1331, 1041, 1414, 1434, 88, 92, "trav"); box(1345, 1330, 1400, 1400, 92, 100, "dark")
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=.42)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
from_bm(bm, "terra", Matrix.Translation(W(1372, 92, 1110)))                   # taboon

LAYER[0] = "pergola"
if REF:   # slim white aluminium louvre pergola over the terrace
    for x in (60, 1180):
        for z in (1120, 1420): box(x - 5, z - 5, x + 5, z + 5, -2, HF - 10, "metalw")
    box(40, 1115, 1200, 1128, HF - 24, HF - 10, "metalw"); box(40, 1410, 1200, 1425, HF - 24, HF - 10, "metalw")
    for z in range(1128, 1412, 16): box(40, z, 1200, z + 3, HF - 23, HF - 11, "metalw")
else:
    for x in (100, 433, 767, 1100):
        for z in (1080, 1410): box(x - 7, z - 7, x + 7, z + 7, 0, 270, "oak")
    for z in (1080, 1410): box(93, z - 9, 1107, z + 9, 270, 290, "oak")
    for x in range(110, 1101, 55): box(x - 4, 1070, x + 4, 1420, 290, 302, "woak")
    for x in range(95, 1105, 3): box(x, 1070, x + 2.2, 1420, 302, 304, "reed")  # woven reed shading
LAYER[0] = "site"

def branch(p0, p1, r0, r1, m="trunk"):
    d = p1 - p0; L = d.length
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r0, radius2=r1, depth=L)
    mw = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    from_bm(bm, m, mw, smooth=True)
def tree(x, z, r, h, m1="leaf", m2="leaf2", y0=-40, n=9, layer=None):
    if layer: LAYER_SAVE = LAYER[0]; LAYER[0] = layer
    top = y0 + h * .55
    cyl(x, z, r * .09, y0, top, "trunk", 10, r2=r * .06)
    rr = random.Random(x * 7 + z * 3).random
    for i in range(n):
        bx, bz, by = x + (rr() - .5) * r * 1.1, z + (rr() - .5) * r * 1.1, y0 + h * .58 + rr() * h * .38
        branch(W(x, top - h * .05, z), W(x + (bx - x) * .8, by - r * .1, z + (bz - z) * .8), r * .045 / 100, r * .015 / 100)
        ball(bx, bz, r * (.36 + rr() * .2), by, m1 if i % 2 else m2, disp=.5)
    if layer: LAYER[0] = LAYER_SAVE
for (a, k) in TREES_LATE: tree(*a, layer="ground", **k)
def cone(x, z, r, h, m):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=r / 100, radius2=.02, depth=h / 100)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=14, use_grid_fill=True)
    from_bm(bm, m, Matrix.Translation(W(x, -40 + h / 2 + 20, z)), disp=.12, seed=x % 50)
    cyl(x, z, 8, -40, -20, "trunk", 8)
def pot(x, z, r, y=0):
    cyl(x, z, r, y, y + r * 1.4, "terra", 20, r2=r * .8)
def drift(x0, z0, x1, z1, n, r, m, y=-40):
    for _ in range(n): ball(x0 + rnd() * (x1 - x0), z0 + rnd() * (z1 - z0), r * (.7 + rnd() * .5), y + r * .6, m, disp=.3, sub=2)

tree(1330, -182, 190, 620)
box(560, 1434, 780, 1714, -40, -38, "gravel")
for z in range(1460, 1700, 70):
    o = 10 if z % 140 else -10; box(600 + o, z, 740 + o, z + 45, -38, -35, "pave")
box(40, 1440, 420, 1700, -40, -38.5, "gravel")
tree(200, 1560, 170, 430, "olive", "olive", -38)
cyl(160, 1540, 9, -38, 120, "trunk", 8); cyl(235, 1585, 8, -38, 110, "trunk", 8)
box(-40, 1620, 40, 1700, -40, 10, "stone")
box(420, 1440, 450, 1714, -40, 5, "stone"); box(890, 1440, 920, 1714, -40, 5, "stone")
drift(455, 1450, 555, 1700, 30, 20, "lav"); drift(785, 1450, 885, 1700, 30, 20, "lav")
drift(930, 1450, 1240, 1520, 24, 24, "rose"); drift(930, 1530, 1240, 1600, 20, 16, "gaura")
drift(-40, 1440, 30, 1610, 10, 22, "rose")
if not JO: box(930, 1610, 1240, 1714, -40, -39, "lawn")
for z in (1460, 1560, 1660):
    box(1290, z, 1520, z + 70, -40, 15, "corten"); box(1296, z + 6, 1514, z + 64, 15, 17, "soil")
    drift(1305, z + 10, 1505, z + 60, 9, 13, "leaf" if z % 200 else "rose", -23)
for z in (1150, 1330):
    tree(1495, z, 80, 220, "citrus", "citrus")
    for _ in range(8): ball(1495 + (rnd() - .5) * 90, z + (rnd() - .5) * 90, 5, 90 + rnd() * 90, "orange", disp=0, sub=2)
tree(60, 1500, 130, 320, "leaf2", "leaf")
if not JO: cone(470, 1720, 45, 620, "cyp"); cone(850, 1720, 45, 620, "cyp")
def agave(x, z, r, y=-40, n=22):
    rr = random.Random(int(x * 13 + z)).random; vs, fs = [], []
    for i in range(n):
        a = i * 2.399 + rr() * .3; ring = i / n; up = .35 + .9 * (1 - ring); L = r * (.55 + .45 * ring)
        d = Vector((math.cos(a), math.sin(a), 0)); side = Vector((-d.y, d.x, 0))
        base = W(x, y + 4, z); tip = base + (d * math.cos(up) * L + Vector((0, 0, math.sin(up) * L))) / 100
        w = r * .09 / 100; mid = base + (tip - base) * .35 + Vector((0, 0, .02))
        o = len(vs); vs += [base - side * w * .6, mid - side * w, tip, mid + side * w, base + side * w * .6]
        fs.append((o, o + 1, o + 2, o + 3, o + 4))
    add_geo("agave", vs, fs, smooth=True)
def amphora(x, z, h, y=-40):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1)
    for v in bm.verts:
        t = (v.co.z + 1) / 2; k = .55 + .45 * math.sin(math.pi * min(1, t * 1.15)) if t < .86 else .32
        v.co.x *= k; v.co.y *= k
    from_bm(bm, "terra", Matrix.Translation(W(x, y + h / 2, z)) @ Matrix.Diagonal((h * .32 / 100, h * .32 / 100, h / 200, 1)))
if JO:   # Mediterranean dry garden: gravel, olives, pomegranate, agaves, grasses, silver & aromatic shrubs
    box(920, 1440, 1250, 1720, -40, -38.5, "gravel")
    tree(960, 1690, 125, 380, "olive", "olive", -38); cyl(935, 1675, 8, -38, 110, "trunk", 8); cyl(990, 1705, 7, -38, 100, "trunk", 8)
    tree(330, 1490, 75, 260, "leaf2", "leaf", -38, n=7)                                # pomegranate
    for _ in range(10): ball(330 + (rnd() - .5) * 110, 1490 + (rnd() - .5) * 110, 5, 140 + rnd() * 70, "pomfruit", disp=0, sub=2)
    for (x, z) in ((470, 1705), (850, 1705)):                                          # amphorae instead of cypresses
        box(x - 32, z - 32, x + 32, z + 32, -40, -10, "stone"); amphora(x, z, 105, -10)
    box(590, 1690, 750, 1730, -40, 4, "stone"); box(580, 1685, 760, 1735, 4, 10, "trav")   # stone bench at the path end
    for (x, z, r) in ((975, 1480, 55), (1200, 1700, 60), (1265, 1150, 50), (-10, 1660, 55), (400, 1690, 45)): agave(x, z, r)
    for (x, z) in ((1250, 1430), (-20, 1445)):
        cyl(x, z, 34, -40, 30, "terra", 32, r2=26); agave(x, z, 55, 30)
    drift(960, 1530, 1240, 1600, 12, 22, "stipa"); drift(470, 1470, 545, 1690, 8, 20, "stipa"); drift(795, 1470, 870, 1690, 8, 20, "stipa")
    drift(1140, 1450, 1245, 1530, 10, 20, "sant"); drift(940, 1620, 1010, 1710, 8, 20, "sant"); drift(60, 1630, 400, 1700, 12, 18, "sant")
    drift(1150, 1560, 1245, 1700, 10, 24, "rose"); drift(250, 1440, 410, 1520, 8, 22, "lav")
box(1450, 960, 1540, 1040, -40, -30, "oak"); box(1530, 950, 1545, 1050, -40, 210, "stone")
cyl(1520, 1000, 2, 190, 210, "corten", 8)
box(1390, -340, 1520, -250, -40, 110, "woak"); box(1385, -345, 1525, -245, 110, 125, "tile")
box(1390, -250, 1520, -150, -40, 80, "mesh")
box(1170, 1395, 1230, 1430, -2, 40, "stone"); tree(1200, 1412, 70, 260, "olive", "olive", 40)
pot(130, 1100, 22); pot(175, 1120, 16); pot(1200, 1090, 20)
if not REF:
    for x in range(40, 1520, 60):
        if x < 440 or x > 880: ball(x, 1730, 38, -5, "leaf" if x % 120 else "leaf2", disp=.35)
for x in range(1250, 1520, 70): ball(x, -380, 35, -10, "leaf2")
# stone cladding at chosen points
if not REF:
    box(326, 1066, 580, 1072, 0, HF, "stone", "ground")
    box(627, -6, 665, 0, 0, HF, "stone", "ground"); box(775, -6, 815, 0, 0, HF, "stone", "ground")
    box(665, -6, 775, 0, 220, HF, "stone", "ground")
    box(1235, 880, 1241, 1066, 0, HF, "stone", "ground")
    box(440, -6, 627, 0, FL, FL + FH, "stone", "first")
LAYER[0] = "first"; pot(560, 960, 26, FL); tree(560, 960, 60, 190, "olive", "olive", FL + 30); pot(1180, 1010, 22, FL)
LAYER[0] = "site"
if REF:
    # low plastered garden walls with a gap for the path, front and back
    for (x0, x1) in ((-150, 640), (800, 1600)): box(x0, -520, x1, -490, -40, 55, "wall"); box(x0, -522, x1, -488, 55, 59, "whitepl")
    for (x0, x1) in ((-150, 560), (780, 1600)): box(x0, 1790, x1, 1820, -40, 45, "wall"); box(x0, 1788, x1, 1822, 45, 49, "whitepl")
    for z in range(-480, -10, 55): box(660, z, 780, z + 40, -40, -36, "pave")             # stone slabs to the door
    # red-leaf ornamental trees, a weeping willow, flowering shrubs at the entry
    tree(230, -260, 120, 380, "red", "red", n=8); tree(1000, -300, 130, 400, "red", "red", n=8)
    tree(1500, -700, 260, 760, "willow", "willow", n=10)
    drift(40, -470, 560, -330, 18, 34, "leaf"); drift(820, -470, 1200, -340, 14, 30, "gaura"); drift(300, -420, 600, -300, 14, 22, "lav")
    drift(830, -330, 1150, -250, 10, 20, "stipa")
    tree(-250, 1300, 120, 380, "red", "red", n=8); tree(1420, 1650, 120, 380, "red", "red", n=8)
    # jasmine cascading over the upper balcony edge
    for x in range(30, 1220, 45): ball(x, 1072, 16, FL - 8, "jasmine", disp=.2, sub=2)
# soft background: low hills/neighbouring trees so the horizon is not empty
for i in range(26):
    a = i / 26 * 2 * math.pi; R = 2300 + rnd() * 400
    tree(617 + math.cos(a) * R, 533 + math.sin(a) * R, 260 + rnd() * 120, 700 + rnd() * 300, "far", "far2", n=7)

HARD = [(-5, -5, 1240, 1071), (0, 1041, 1440, 1434), (590, -430, 850, 0), (550, 1430, 790, 1720), (30, 1430, 430, 1710),
        (410, 1430, 560, 1720), (780, 1430, 930, 1720), (920, 1440, 1250, 1605), (1280, 1450, 1530, 1740),
        (1440, 950, 1550, 1055), (1380, -350, 1530, -145), (-50, 1430, 45, 1710), (1160, 1390, 1240, 1435)]
if JO: HARD += [(915, 1430, 1260, 1745), (-60, 1420, 1290, 1460), (1230, 1410, 1290, 1470)]
gv, gf = [], []
for gx in range(-900, 2500, 50):
    for gz in range(-800, 2800, 50):
        cx, cz = gx + 25, gz + 25
        if any(a <= cx <= c and b <= cz <= d for (a, b, c, d) in HARD): continue
        o = len(gv); gv += [W(gx, -40, gz + 50), W(gx + 50, -40, gz + 50), W(gx + 50, -40, gz), W(gx, -40, gz)]
        gf.append((o, o + 1, o + 2, o + 3))
add_geo("grassfx", gv, gf)

# ------------------------------------------------------------------ objects (one per layer+material), box UVs in metres
COLL = {}; OBJ = []
for (layer, mname), bk in BK.items():
    if layer not in COLL:
        c = bpy.data.collections.new(layer); SC.collection.children.link(c); COLL[layer] = c
    me = bpy.data.meshes.new(f"{layer}_{mname}")
    me.from_pydata([tuple(v) for v in bk.v], [], bk.f)
    me.validate(); me.update()
    me.polygons.foreach_set("use_smooth", bk.sm[:len(me.polygons)])
    uvl = me.uv_layers.new(name="UV")
    for p in me.polygons:
        n = p.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = (co.y, co.z) if ax == 0 else (co.x, co.z) if ax == 1 else (co.x, co.y)
    me.materials.append(MATS[mname])
    ob = bpy.data.objects.new(me.name, me); COLL[layer].objects.link(ob); OBJ.append((mname, ob))
    BEV = {"wall": .006, "concrete": .006, "oak": .006, "woak": .006, "trav": .006, "stone": .008, "corten": .004,
           "pave": .004, "white": .006, "frame": .002, "boards": .002}
    if JO and layer in ("ground", "pergola", "site", "first"):
        BEV.update({"sage": .04, "linen": .055, "linen2": .055, "boucle": .07, "fab": .04, "fab2": .04, "rattan": .03, "oak": .012, "trav": .01})
    if mname in BEV:
        bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = BEV[mname]; bv.segments = 6 if BEV[mname] > .02 else 2
        bv.limit_method = "ANGLE"; bv.harden_normals = False
        if BEV[mname] > .02:
            sub = ob.modifiers.new("soft", "SUBSURF"); sub.levels = sub.render_levels = 1
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))

# ------------------------------------------------------------------ vegetation: real leaves, flowers and grass blades
# Every foliage mass becomes an emitter; small leaf sprigs, flower spikes and grass clumps are instanced on it.
def leafmat(name, c1, c2, rough=.5, transl=.3):
    m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial"); b = node(nt, "ShaderNodeBsdfPrincipled", Roughness=rough)
    oi = node(nt, "ShaderNodeObjectInfo"); r = node(nt, "ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = hexc(c1); r.color_ramp.elements[1].color = hexc(c2)
    nt.links.new(oi.outputs["Random"], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Base Color"])
    tr = node(nt, "ShaderNodeBsdfTranslucent"); nt.links.new(r.outputs[0], tr.inputs[0])
    mx = node(nt, "ShaderNodeMixShader"); mx.inputs[0].default_value = transl
    nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
    return m

PROTO = bpy.data.collections.new("protos"); SC.collection.children.link(PROTO)
def proto(name, parts, mats):
    """parts: list of (verts, faces, mat_index); everything points along +X (the particle axis)."""
    me = bpy.data.meshes.new(name); V, F, MI = [], [], []
    for (vs, fs, mi) in parts:
        o = len(V); V += vs; F += [tuple(i + o for i in f) for f in fs]; MI += [mi] * len(fs)
    me.from_pydata(V, [], F); me.update()
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set("material_index", MI); me.polygons.foreach_set("use_smooth", [True] * len(F))
    ob = bpy.data.objects.new(name, me); PROTO.objects.link(ob); ob.location = (0, 0, -200)
    return ob

def leaf(L, Wd, at, yaw, pitch, curl=.25):
    base = [(0, 0), (.25, .45), (.6, .5), (1, 0), (.6, -.5), (.25, -.45)]
    vs = [Vector((u * L, w * Wd, curl * Wd * (abs(w) * 2) - curl * L * u * u * .3)) for (u, w) in base]
    R = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "X")
    return [tuple(at + R @ v) for v in vs], [(0, 1, 2, 3, 4, 5)]

def sprig(name, mat, L, Wd, n, length, spread=.9, seed=1):
    rr = random.Random(seed).random; parts = []
    parts.append(([(0, -.002, 0), (length, -.001, 0), (length, .001, 0), (0, .002, 0)], [(0, 1, 2, 3)], 1))
    for i in range(n):
        t = .15 + .85 * i / max(1, n - 1); side = 1 if i % 2 else -1
        vs, fs = leaf(L * (.7 + .3 * rr()), Wd, Vector((t * length, 0, 0)), side * spread * (.6 + .4 * rr()), rr() * 3.14)
        parts.append((vs, fs, 0))
    return proto(name, parts, [mat, MATS["trunk"]])

def spikes(name, stem_mat, flower_mat, n, h, fr, fh, seed=1, wiry=False):
    rr = random.Random(seed).random; parts = []
    for i in range(n):
        a, lean = rr() * 6.28, .15 + rr() * .25
        tip = Vector((h * (.75 + .25 * rr()), math.cos(a) * lean * h, math.sin(a) * lean * h))
        side = Vector((0, -math.sin(a), math.cos(a))) * .0025
        parts.append(([tuple(-side), tuple(tip * .98 - side * .3), tuple(tip * .98 + side * .3), tuple(side)], [(0, 1, 2, 3)], 0))
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        for k in range(1 if not wiry else 5):
            c = tip * (1 - k * .12) + Vector((0, (rr() - .5) * .04, (rr() - .5) * .04)) * k
            sx = fh / 2 if not wiry else fr
            parts.append(([tuple(c + Vector((v.co.x * sx, v.co.y * fr, v.co.z * fr))) for v in bm.verts],
                          [tuple(v.index for v in f.verts) for f in bm.faces], 1))
        bm.free()
    return proto(name, parts, [stem_mat, flower_mat])

def grass_clump(name, mat, n, h, seed=1):
    rr = random.Random(seed).random; parts = []
    for i in range(n):
        a = rr() * 6.28; r0 = rr() * .02; hh = h * (.55 + .6 * rr()); lean = (rr() - .3) * .5 * hh
        bx, bz = math.cos(a) * r0, math.sin(a) * r0
        w = .003 + rr() * .002; px, pz = -math.sin(a) * w, math.cos(a) * w
        vs = [(0, bx - px, bz - pz), (hh * .5, bx + math.cos(a) * lean * .3 - px * .7, bz + math.sin(a) * lean * .3 - pz * .7),
              (hh, bx + math.cos(a) * lean, bz + math.sin(a) * lean),
              (hh * .5, bx + math.cos(a) * lean * .3 + px * .7, bz + math.sin(a) * lean * .3 + pz * .7), (0, bx + px, bz + pz)]
        parts.append((vs, [(0, 1, 2, 3, 4)], 0))
    return proto(name, parts, [mat])

L_leaf = leafmat("L_leaf", "#2f4a1c", "#6d8f3a", .45)
L_olive = leafmat("L_olive", "#6f7d5c", "#b8c0a8", .65, .2)
L_cyp = leafmat("L_cyp", "#1e3018", "#3d5a2c", .7, .15)
L_cit = leafmat("L_citrus", "#1f3a12", "#43682a", .3, .2)
L_rose = leafmat("L_rosemary", "#4a5e3e", "#7d9268", .7, .2)
L_grass = leafmat("L_grass", "#4c6a24", "#a2ad5c", .6, .35)
F_lav = leafmat("F_lav", "#5c4a96", "#9a86cc", .8, .2)
F_gaura = leafmat("F_gaura", "#f4f0e8", "#e8c8d0", .7, .3)
S_stem = leafmat("S_stem", "#6d7d55", "#8f9c74", .8, .1)

P = {
    "leaf":   (sprig("p_leaf", L_leaf, .055, .03, 7, .16, seed=1), 900, 1.0),
    "leaf2":  (sprig("p_leaf2", L_leaf, .06, .032, 7, .17, seed=2), 900, 1.0),
    "far":    (sprig("p_far", L_leaf, .14, .08, 6, .35, seed=3), 120, 1.0),
    "far2":   (sprig("p_far2", L_leaf, .14, .08, 6, .35, seed=4), 120, 1.0),
    "olive":  (sprig("p_olive", L_olive, .065, .012, 11, .2, spread=1.1, seed=5), 1400, 1.0),
    "citrus": (sprig("p_citrus", L_cit, .08, .04, 6, .18, seed=6), 900, 1.0),
    "cyp":    (sprig("p_cyp", L_cyp, .03, .012, 14, .12, spread=1.3, seed=7), 2800, 1.0),
    "rose":   (sprig("p_rose", L_rose, .025, .004, 16, .14, spread=1.2, seed=8), 2500, 1.0),
    "lav":    (spikes("p_lav", S_stem, F_lav, 9, .32, .009, .07, seed=9), 260, 1.0),
    "gaura":  (spikes("p_gaura", S_stem, F_gaura, 7, .45, .008, .02, seed=10, wiry=True), 160, 1.0),
    "grassfx": (grass_clump("p_grass", L_grass, 9, .11, seed=11), 260, 1.0),
    "stipa":  (grass_clump("p_stipa", leafmat("L_stipa", "#a8924e", "#e0d09a", .8, .4), 30, .55, seed=12), 120, 1.0),
    "sant":   (sprig("p_sant", L_olive, .02, .006, 14, .09, spread=1.3, seed=13), 2500, 1.0),
    "red":    (sprig("p_red", leafmat("L_red", "#6e140e", "#c43a26", .45, .45), .06, .035, 7, .16, seed=14), 900, 1.0),
    "willow": (None, 140, 1.0), "jasmine": (None, 900, 1.0),
}
def strand(name, mat, length, n, flower=None, seed=1):
    """Hanging strand along -X (points down once its X axis is aligned to +Z... then flipped)."""
    rr = random.Random(seed).random; parts = [([(0, -.002, 0), (-length, -.001, 0), (-length, .001, 0), (0, .002, 0)], [(0, 1, 2, 3)], 1)]
    for i in range(n):
        t = (i + .5) / n; vs, fs = leaf(.05 + .02 * rr(), .012, Vector((-t * length, 0, 0)), 3.14 + (1 if i % 2 else -1) * (.4 + .3 * rr()), rr() * 3.14)
        parts.append((vs, fs, 0))
        if flower and i % 3 == 0:
            bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=.009)
            c = Vector((-t * length, (rr() - .5) * .03, (rr() - .5) * .03))
            parts.append(([tuple(c + v.co) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces], 2)); bm.free()
    return proto(name, parts, [mat, MATS["trunk"]] + ([flower] if flower else []))
if REF:
    P["willow"] = (strand("p_willow", leafmat("L_willow", "#6e8a2a", "#b4c06a", .5, .4), 1.6, 40, seed=15), 140, 1.0)
    P["jasmine"] = (strand("p_jasmine", L_leaf, .7, 18, F_gaura, seed=16), 900, 1.0)
UPRIGHT = {"lav", "gaura", "grassfx", "stipa", "willow", "jasmine"}
for (mname, ob) in OBJ:
    if mname not in P: continue
    pr, dens, size = P[mname]
    if pr is None: continue
    area = sum(p.area for p in ob.data.polygons)
    cnt = int(min(1_500_000, area * dens))
    ps = bpy.data.particles.new(f"ps_{ob.name}")
    ps.type = "HAIR"; ps.count = cnt; ps.hair_length = 1.0; ps.emit_from = "FACE"; ps.use_even_distribution = True
    ps.distribution = "RAND"; ps.render_type = "OBJECT"; ps.instance_object = pr
    ps.particle_size = size; ps.size_random = .45; ps.use_advanced_hair = True; ps.use_rotations = True
    if mname in UPRIGHT:
        ps.rotation_mode = "GLOB_Z"; ps.rotation_factor_random = .08; ps.phase_factor_random = 2.0
    else:
        ps.rotation_mode = "NOR"; ps.rotation_factor_random = .55; ps.phase_factor_random = 2.0
    mod = ob.modifiers.new("veg", "PARTICLE_SYSTEM"); ob.particle_systems[-1].settings = ps
    ps.display_percentage = 2
    ob.show_instancer_for_render = mname not in ("grassfx", "stipa")
    ob.show_instancer_for_viewport = True
    print("veg", ob.name, cnt, flush=True)

# ------------------------------------------------------------------ light & world
# North is (+X, +Y).  Afternoon sun from the south-west, ~35 deg high.
SUN_AZ, SUN_EL = math.radians(200), math.radians(22 if JO else 34)   # azimuth from +X counter-clockwise
sd = Vector((math.cos(SUN_EL) * math.cos(SUN_AZ), math.sin(SUN_EL) * 0 + math.cos(SUN_EL) * math.sin(SUN_AZ), math.sin(SUN_EL)))
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 4.2; sun.angle = math.radians(1.2)
sun.color = (1.0, .93, .82)
so = bpy.data.objects.new("sun", sun); SC.collection.objects.link(so)
so.rotation_euler = (-sd).to_track_quat("-Z", "Y").to_euler()

world = bpy.data.worlds.new("sky"); SC.world = world; world.use_nodes = True
wn = world.node_tree; wn.nodes.clear()
sky = wn.nodes.new("ShaderNodeTexSky")
try: sky.sky_type = "MULTIPLE_SCATTERING"
except Exception: sky.sky_type = "SINGLE_SCATTERING"
try:
    sky.sun_disc = False; sky.sun_elevation = SUN_EL; sky.sun_rotation = math.atan2(sd.x, sd.y)
    sky.altitude = 200; sky.air_density = 1.2; sky.aerosol_density = 1.5
except Exception as e: print("sky opt", e)
bg = wn.nodes.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = .22
if REF:   # golden hour with soft procedural clouds
    sun.energy = 6.0; sun.color = (1.0, .74, .48); bg.inputs["Strength"].default_value = .16; SC.view_settings.exposure = .25
    tc = wn.nodes.new("ShaderNodeTexCoord"); mp = wn.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.2, 2.5, 7)
    nz = wn.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.2; nz.inputs["Detail"].default_value = 9
    cr = wn.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = .5; cr.color_ramp.elements[1].position = .72
    sx = wn.nodes.new("ShaderNodeSeparateXYZ"); mr = wn.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = .03; mr.inputs[2].default_value = .3
    ml = wn.nodes.new("ShaderNodeMath"); ml.operation = "MULTIPLY"
    mx = wn.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[7].default_value = (6.0, 4.6, 3.6, 1)
    wn.links.new(tc.outputs["Generated"], mp.inputs[0]); wn.links.new(mp.outputs[0], nz.inputs[0]); wn.links.new(nz.outputs["Fac"], cr.inputs[0])
    wn.links.new(tc.outputs["Generated"], sx.inputs[0]); wn.links.new(sx.outputs[2], mr.inputs[0])
    wn.links.new(cr.outputs[0], ml.inputs[0]); wn.links.new(mr.outputs[0], ml.inputs[1]); wn.links.new(ml.outputs[0], mx.inputs[0])
    wn.links.new(sky.outputs[0], mx.inputs[6])
wo = wn.nodes.new("ShaderNodeOutputWorld")
wn.links.new((mx.outputs[2] if REF else sky.outputs[0]), bg.inputs[0]); wn.links.new(bg.outputs[0], wo.inputs[0])
def set_sun(az_deg, el_deg):
    sd = Vector((math.cos(math.radians(el_deg)) * math.cos(math.radians(az_deg)), math.cos(math.radians(el_deg)) * math.sin(math.radians(az_deg)), math.sin(math.radians(el_deg))))
    so.rotation_euler = (-sd).to_track_quat("-Z", "Y").to_euler()
    try: sky.sun_elevation = math.radians(el_deg); sky.sun_rotation = math.atan2(sd.x, sd.y)
    except Exception: pass

# warm hidden interior light (2700K) so rooms behind the glass are not black
def area(name, p, size, energy, col=(1, .85, .68)):
    l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = energy; l.color = col
    o = bpy.data.objects.new(name, l); o.location = p; SC.collection.objects.link(o)
    return o
for (x, z) in PEND:
    l = bpy.data.lights.new("pend", "POINT"); l.energy = 40; l.color = (1, .76, .5); l.shadow_soft_size = .08
    o = bpy.data.objects.new("pend", l); o.location = W(x, 180, z); SC.collection.objects.link(o)
area("living_cove", W(420, HF - 8, 800), 2.4, 220)
area("kitchen_cove", W(1060, HF - 8, 800), 2.4, 160)
# soft ceiling light in the bedrooms (warm 2700K, hidden coves)
for (x, z, y, sz, e) in ((230, 250, HF - 8, 2.2, 260), (150, 300, FL + FH - 8, 2.0, 220), (780, 420, FL + FH - 8, 2.0, 220),
                         (1080, 480, FL + FH - 8, 2.4, 260), (110, 640, FL + FH - 8, 1.2, 90), (100, 700, HF - 8, 1.2, 90)):
    area("room", W(x, y, z), sz, e)

# ------------------------------------------------------------------ render settings
r = SC.render; r.engine = "CYCLES"
cy = SC.cycles; cy.device = "CPU"; cy.samples = A.samples; cy.use_adaptive_sampling = True
cy.adaptive_threshold = .02; cy.use_denoising = True
try: cy.denoiser = "OPENIMAGEDENOISE"
except Exception: pass
cy.max_bounces = 8; cy.glossy_bounces = 4; cy.transmission_bounces = 8; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.blur_glossy = 1.0
r.threads_mode = "AUTO"
r.resolution_x = A.res; r.resolution_y = int(A.res * 9 / 16); r.resolution_percentage = 100
r.image_settings.file_format = "PNG"
try:
    SC.view_settings.view_transform = "AgX"; SC.view_settings.look = "AgX - Medium High Contrast"
except Exception as e: print("cm", e)
SC.view_settings.exposure = 0.0

# ------------------------------------------------------------------ cameras
def camera(name, eye, look, lens=24, shift=0.0, level=True):
    c = bpy.data.cameras.new(name); c.lens = lens; c.sensor_width = 36; c.shift_y = shift
    c.clip_start = .05; c.clip_end = 300
    o = bpy.data.objects.new(name, c); SC.collection.objects.link(o)
    d = (look - eye)
    if level: d.z = 0   # two-point perspective: verticals stay vertical, framing via shift
    o.location = eye; o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o
CAMS = {
    # standing on the lawn, eye height, looking back at the terrace and vitrines
    "garden_eye": dict(eye=W(1650, 135, 2050), look=W(640, 135, 760), lens=22, shift=.15),
    # higher three-quarter view, as from a neighbour's balcony
    "garden_high": dict(eye=W(1700, 620, 2300), look=W(560, 150, 700), lens=30, shift=0, level=False),
    # from the kitchen corner toward the sofa, vitrines and garden
    "living_jo": dict(eye=W(1110, 140, 990), look=W(330, 120, 720), lens=20, shift=.06),
    # inside the living room, toward the kitchen
    "living": dict(eye=W(300, 145, 985), look=W(1100, 145, 650), lens=20, shift=.05),
    # close-up on planting (for checking the vegetation)
    "detail": dict(eye=W(1100, 110, 1900), look=W(700, 110, 1550), lens=30, shift=.1),
    # whole-house set
    "aerial_n": dict(eye=W(-900, 1150, -1000), look=W(617, 120, 533), lens=28, level=False),
    "aerial_s": dict(eye=W(-800, 1000, 2300), look=W(617, 120, 600), lens=28, level=False),
    "east": dict(eye=W(2350, 150, 750), look=W(1235, 150, 450), lens=24, shift=.2),
    "bedroom": dict(eye=W(395, 140, 385), look=W(170, 95, 110), lens=17, shift=.05),
    "kids": dict(eye=W(1185, FL + 150, 730), look=W(1060, FL + 100, 250), lens=18, shift=.05),
    "balcony": dict(eye=W(1170, FL + 160, 1035), look=W(300, FL + 130, 860), lens=20, shift=.05),
    # straight-on elevations after the reference images (sun set per view to rake across each facade)
    "ref_front": dict(eye=W(620, 160, -1350), look=W(620, 160, 0), lens=28, shift=.16, sun=(140, 15)),
    "ref_garden": dict(eye=W(620, 160, 2300), look=W(620, 160, 1066), lens=24, shift=.16, sun=(220, 16)),
    "ref_east": dict(eye=W(2450, 160, 560), look=W(1235, 160, 560), lens=26, shift=.16, sun=(40, 15)),
    # from the street side, at the entry
    "entry": dict(eye=W(250, 140, -1250), look=W(700, 140, 0), lens=22, shift=.18),
}

os.makedirs(OUT, exist_ok=True)
for v in [s for s in A.views.split(",") if s]:
    cfg = dict(CAMS[v]); sv = cfg.pop("sun", None)
    if sv: set_sun(*sv)
    cam = camera(v, **cfg); SC.camera = cam
    # interior shots: hide the outer trees so they do not cast long shadows into the room
    r.filepath = os.path.join(OUT, f"{A.tag}_{v}.png")
    if not A.no_render:
        print("render", v, flush=True); bpy.ops.render.render(write_still=True); print("saved", r.filepath, flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, f"bachman_{A.tag}.blend"), compress=True)
print("done")
