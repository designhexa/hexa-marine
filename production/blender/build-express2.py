"""
Express 2 - procedural Blender build from production/references/express-2-ga.json + supplied photos.

  blender -b -P production/blender/build-express2.py

Writes express-2.blend, public/models/vessels/express-2.glb and a preview PNG/WebP.
Blender axes: X bow+, Y port+, Z up. s = metres aft of the stem tip.  Visualisation only.
"""
import bpy, bmesh, json, math, os
from pathlib import Path
from mathutils import Matrix, Vector

try:
    ROOT = Path(__file__).resolve().parents[2]
except NameError:
    ROOT = Path(os.environ.get("HEXA_MARINE_ROOT", "D:/Claude/hexa-marine"))
GA = json.loads((ROOT / "production/references/express-2-ga.json").read_text())
LOA, B, T = GA["dimensions"]["loa"], GA["dimensions"]["breadth"], GA["dimensions"]["draft"]
DZ = GA["deckElevations"]
X = lambda s: LOA / 2 - s
# visual waterline, just under the side tyre fenders (client request; the GA draught stays T in the data)
WL = 1.68

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = bpy.data.collections.new("EXPRESS_2")
scene.collection.children.link(col)

# ------------------------------------------------------------------ materials
def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def mat(name, hexcol, metallic=0.0, rough=0.5, emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    rgb = [lin(int(hexcol[i:i + 2], 16) / 255) for i in (1, 3, 5)]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m

TEAL = mat("MAT_TEAL", "#1698B4", 0, 0.45)
BLUE = mat("MAT_ROYAL_BLUE", "#15258C", 0, 0.4)
RED = mat("MAT_ANTIFOUL", "#B0291F", 0, 0.7)
WHITE = mat("MAT_WHITE", "#EDF1F4", 0, 0.45)
GREEN = mat("MAT_DECK_GREEN", "#1F6E4C", 0, 0.8)
RUBBER = mat("MAT_TYRE", "#141619", 0, 0.8)
YELLOW = mat("MAT_YELLOW", "#E7B911", 0, 0.5)
BLACK = mat("MAT_BLACK", "#101215", 0, 0.5)
GLASS = mat("MAT_GLASS", "#0B1620", 0.2, 0.08)
ORANGE = mat("MAT_ORANGE", "#E5521C", 0, 0.5)
RAILG = mat("MAT_FITTING_GREEN", "#1F8357", 0.1, 0.5)
METAL = mat("MAT_METAL", "#9AA4AC", 0.8, 0.35)
DARK = mat("MAT_DARK_STEEL", "#333B42", 0.6, 0.5)
CONSOLE = mat("MAT_CONSOLE_TEAL", "#0C7480", 0, 0.45)
BEIGE = mat("MAT_CABINET_BEIGE", "#D8C6A2", 0, 0.6)
SEAT = mat("MAT_SEAT_BLUE", "#1D3F86", 0, 0.8)
FLOOR = mat("MAT_ROOM_FLOOR", "#D5DADF", 0, 0.8)
WOOD = mat("MAT_WOOD", "#9C7A55", 0, 0.6)
SCREEN = mat("MAT_SCREEN", "#2F7FC2", 0, 0.3, emit=1.2)
RADAR = mat("MAT_RADAR_GREEN", "#38D66B", 0, 0.3, emit=2.0)
FLAGR = mat("MAT_FLAG_RED", "#D31F26", 0, 0.6)
ROOM_MATS = {c: mat("MAT_ROOM_" + c.upper(), h, 0, 0.7) for c, h in {
    "accommodation": "#B9CAD6", "machinery": "#C98A3E", "tank": "#4F7C95", "storage": "#8E9AA3",
    "service": "#9FB4C2", "circulation": "#6F8798", "navigation": "#39B9D7"}.items()}

# ------------------------------------------------------------------ helpers
def empty(name, parent=None, **props):
    o = bpy.data.objects.new(name, None)
    col.objects.link(o)
    o.parent = parent
    for k, v in props.items():
        o[k] = v
    return o

def obj(name, bm, parent, mats, smooth=False, **props):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    o.parent = parent
    for k, v in props.items():
        o[k] = v
    return o

class Mesh:
    """accumulates primitives with a material index each"""
    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def _tag(self, before, m):
        if m not in self.mats:
            self.mats.append(m)
        i = self.mats.index(m)
        for f in self.bm.faces:
            if f not in before:
                f.material_index = i

    def box(self, c, s, m, rot=(0, 0, 0)):
        before = set(self.bm.faces)
        mx = (Matrix.Translation(c) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y")
              @ Matrix.Rotation(rot[0], 4, "X") @ Matrix.Diagonal((*s, 1)))
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=mx)
        self._tag(before, m)

    def rod(self, a, b, r, m, r2=None, seg=10):
        before = set(self.bm.faces)
        a, b = Vector(a), Vector(b)
        d = b - a
        mx = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length, matrix=mx)
        self._tag(before, m)

    def ball(self, c, r, m, s=(1, 1, 1)):
        before = set(self.bm.faces)
        bmesh.ops.create_uvsphere(self.bm, u_segments=16, v_segments=10, radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
        self._tag(before, m)

    def torus(self, c, R, r, m, axis="Y", seg=18, prof=8):
        before = set(self.bm.faces)
        rows = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring = []
            for k in range(prof):
                p = 2 * math.pi * k / prof
                u, v, w = (R + r * math.cos(p)) * math.cos(a), (R + r * math.cos(p)) * math.sin(a), r * math.sin(p)
                q = (u, w, v) if axis == "Y" else (w, u, v) if axis == "X" else (u, v, w)
                ring.append(self.bm.verts.new((c[0] + q[0], c[1] + q[1], c[2] + q[2])))
            rows.append(ring)
        for i in range(seg):
            for k in range(prof):
                f = self.bm.faces.new((rows[i][k], rows[(i + 1) % seg][k], rows[(i + 1) % seg][(k + 1) % prof], rows[i][(k + 1) % prof]))
                f.smooth = True
        self._tag(before, m)

    def quad(self, pts, m):
        before = set(self.bm.faces)
        self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        self._tag(before, m)

    def make(self, name, parent, **props):
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        return obj(name, self.bm, parent, self.mats, **props)

def interp(tbl, s):
    if s <= tbl[0][0]:
        return tbl[0][1]
    for (a, va), (b, vb) in zip(tbl, tbl[1:]):
        if a <= s <= b:
            return va + (vb - va) * (s - a) / (b - a)
    return tbl[-1][1]

# ------------------------------------------------------------------ hull form (hard-chine planing hull)
ZD = [(0, 3.35), (5, 3.1), (9, 2.8), (11, 2.7), (LOA, 2.65)]                                   # main deck sheer
ZK = [(0, 3.2), (0.4, 2.7), (1.45, 1.75), (2.4, 0.9), (3.6, 0.42), (5, 0.35), (10, 0.42), (14, 0.55), (LOA, 0.85)]
ZC = [(0, 3.27), (0.4, 2.95), (1.45, 2.35), (2.4, 1.85), (3.6, 1.45), (6, 1.02), (10, 0.92), (LOA, 1.05)]

def hb(s):
    t = min(s, 6.0) / 6.0
    w = B / 2 * max(0.0, 1 - (1 - t) ** 2) ** 0.85
    if s > 16:
        w *= 1 - 0.025 * (s - 16) / (LOA - 16)
    return max(0.17, w)

def section(s):
    """(bottom strip, topside strip) as (half-breadth, z) lists; chine is shared but kept sharp"""
    w, zk, zc, zd = hb(s), interp(ZK, s), interp(ZC, s), interp(ZD, s)
    cw = w * (0.9 - 0.25 * max(0.0, 1 - s / 7))
    bottom = [(cw * f, zk + (zc - zk) * f ** 1.15) for f in (0, 0.25, 0.5, 0.75, 1.0)]
    top = []
    for i in range(11):
        f = i / 10
        top.append((cw + (w - cw) * (1 - (1 - f) ** 2), zc + (zd - zc) * f))
    return bottom, top

def side_y(s, z):
    _, top = section(s)
    for (y0, z0), (y1, z1) in zip(top, top[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
    return top[-1][0] if z > top[-1][1] else top[0][0]

root = empty("VESSEL_ROOT", vessel="Express 2", units="m", call_sign=GA["meta"]["callSign"])
decks = {k: empty(k, root, deck_id=k, elevation=z) for k, z in DZ.items()}
D0, D1, D2 = decks.values()

def build_hull():
    ns = 90
    S = [0.04 + (LOA - 0.04) * (i / (ns - 1)) for i in range(ns)]
    bm = bmesh.new()
    def strip(sgn, which):
        verts = [[bm.verts.new((X(s), sgn * y, z)) for y, z in section(s)[which]] for s in S]
        for i in range(ns - 1):
            for j in range(len(verts[0]) - 1):
                q = (verts[i][j], verts[i + 1][j], verts[i + 1][j + 1], verts[i][j + 1])
                bm.faces.new(q if sgn > 0 else tuple(reversed(q))).smooth = True
    for sgn in (1, -1):          # separate strips keep the chine and keel crisp
        strip(sgn, 0)
        strip(sgn, 1)
    bo, tp = section(LOA)
    half = bo + tp[1:]
    ring = [(X(LOA), -y, z) for y, z in reversed(half)] + [(X(LOA), y, z) for y, z in half[1:]]
    bm.faces.new([bm.verts.new(p) for p in ring])
    # cut the paint lines into the mesh so the colour boundaries are clean
    BOOT = WL + 0.09
    BOW_P, BOW_N = Vector((X(4.7), 0, T)), Vector((1, 0, -1.45)).normalized()
    for co, no in ((Vector((0, 0, BOOT)), Vector((0, 0, 1))), (BOW_P, BOW_N)):
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=co, plane_no=no)
    for f in bm.faces:
        c = f.calc_center_median()
        f.material_index = 2 if c.z < BOOT else 1 if (c - BOW_P).dot(BOW_N) > 0 else 0
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return obj("HULL", bm, root, [TEAL, BLUE, RED], part="hull-midbody")

hull = build_hull()

def lettering(name, text, size, s0, z0, sgn):
    """text wrapped onto the hull side"""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.size = size
    cu.align_x = "CENTER"
    cu.space_character = 1.15
    tmp = bpy.data.objects.new(name + "_T", cu)
    col.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    for v in me.vertices:
        u, h = v.co.x, v.co.y
        s = s0 - u if sgn < 0 else s0 + u
        v.co = (X(s), sgn * (side_y(s, z0 + h) + 0.025), z0 + h)
    me.materials.append(WHITE)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    o.parent = hull

for sg, nm in ((-1, "SB"), (1, "PS")):
    lettering("HULL_NAME_" + nm, "EXPRESS 2", 0.36, 3.0, 2.3, sg)

# ------------------------------------------------------------------ main deck + gunwale
def deck_strip(name, parent, s0, s1, m, inset=0.0, lift=0.0, n=60, part="deck-floor"):
    me = Mesh()
    S = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
    for a, b in zip(S, S[1:]):
        pa, pb = max(0.02, hb(a) - inset), max(0.02, hb(b) - inset)
        za, zb = interp(ZD, a) + lift, interp(ZD, b) + lift
        me.quad([(X(a), -pa, za), (X(a), pa, za), (X(b), pb, zb), (X(b), -pb, zb)], m)
    return me.make(name, parent, part=part)

# main deck, left open over the sunken passenger room (s 9.95-11.9) and the aisle step behind it
def main_deck():
    me = Mesh()
    S = sorted({0.05 + (LOA - 0.07) * i / 70 for i in range(71)} | {9.95, 11.9, 12.1})
    for a, b in zip(S, S[1:]):
        m = (a + b) / 2
        hole = 1.87 if 9.95 < m < 11.9 else 0.3 if 11.9 < m < 12.1 else 0.0
        pa, pb, za, zb = hb(a), hb(b), interp(ZD, a), interp(ZD, b)
        for lo, hi in ([(-1, 1)] if not hole else [(-1, "-"), ("+", 1)]):
            ya0, yb0 = (-pa, -pb) if lo == -1 else (hole, hole)
            ya1, yb1 = (pa, pb) if hi == 1 else (-hole, -hole)
            me.quad([(X(a), ya0, za), (X(a), ya1, za), (X(b), yb1, zb), (X(b), yb0, zb)], GREEN)
    me.make("MAIN_DECK", D1, part="deck-floor")
main_deck()

me = Mesh()
for sg in (-1, 1):
    S = [0.15 + (LOA - 0.15) * i / 60 for i in range(61)]
    for a, b in zip(S, S[1:]):
        me.rod((X(a), sg * hb(a), interp(ZD, a)), (X(b), sg * hb(b), interp(ZD, b)), 0.075, BLUE if a < 5.5 else TEAL, seg=8)
        # rubbing strake below the deck edge
        za, zb = interp(ZD, a) - 0.42, interp(ZD, b) - 0.42
        if a > 5.0:
            me.rod((X(a), sg * (side_y(a, za) + 0.02), za), (X(b), sg * (side_y(b, zb) + 0.02), zb), 0.05, TEAL, seg=6)
me.make("GUNWALE", hull, part="detail")

# tyre fenders along both sides (in pairs, as in the photos) and the bow tyre
me = Mesh()
s = 6.4
pair = 0
while s < LOA - 0.5:
    for d in (0.0, 0.62):
        ss = s + d
        if ss < LOA - 0.3:
            z = interp(ZD, ss) - 0.42
            for sg in (-1, 1):
                me.torus((X(ss), sg * (side_y(ss, z) + 0.13), z), 0.2, 0.095, RUBBER)
    s += 1.75
    pair += 1
# one thick fender wrapped round the stem
bow_path = [(X(0.75), -(hb(0.75) + 0.1), 2.94), (X(0.3), -(hb(0.3) + 0.14), 2.98), (X(-0.06), -0.3, 3.0), (X(-0.14), 0, 3.0),
            (X(-0.06), 0.3, 3.0), (X(0.3), hb(0.3) + 0.14, 2.98), (X(0.75), hb(0.75) + 0.1, 2.94)]
for k, (a_, b_) in enumerate(zip(bow_path, bow_path[1:])):
    r = 0.14 if k in (0, 5) else 0.23
    me.rod(a_, b_, r, RUBBER, seg=18)
    me.ball(b_, r if k < 5 else 0.14, RUBBER)
me.make("FENDERS_TYRE", hull, part="detail")

# ------------------------------------------------------------------ forward trunk + aft house (D01)
TRUNK_TOP = [(5.3, 4.42), (5.9, 3.8), (9.95, 3.8), (10.0, 4.75), (12.35, 4.7)]
house_w = lambda s: max(0.06, min(hb(s) - 0.42, 1.98))
BAND_HI = [(0.45, 3.4), (1.6, 3.42), (4, 3.55), (8, 3.7), (12.35, 4.2)]
BAND_LO = [(0.45, 2.5), (5.5, 2.5), (8, 3.05), (12.35, 3.65)]

def trunk_levels(s):
    """(z, colour of the band above it) levels that follow the painted sweep exactly"""
    zd = interp(ZD, s)
    top = max(zd + 0.02, interp(TRUNK_TOP, s))
    lo = min(top, max(zd, interp(BAND_LO, s)))
    hi = min(top, max(lo, interp(BAND_HI, s)))
    z = [zd + (lo - zd) * k / 3 for k in range(3)] + [lo + (hi - lo) * k / 3 for k in range(3)] + [hi + (top - hi) * k / 3 for k in range(4)]
    return z, zd, top

BAND_COL = [TEAL] * 3 + [BLUE] * 3 + [WHITE] * 3

# forward of the wheelhouse the bulwark is two thin plates along the deck edges; the open deck between them is the
# main way to the centre door
DOOR_HW = 0.5
BULWARK_T = 0.06
BOW_TOP = [(0.2, 3.5), (1.6, 3.62), (3.0, 3.92), (5.3, 4.42)]
outer_w = lambda s: max(0.12, min(hb(s) - interp([(0.2, 0.03), (3.0, 0.28), (5.3, 0.42)], s), 1.98))

# nose: the outer face leans in and the top is set back, so the bulwark gets real thickness at the bow and thins aft
bw_lean = lambda s: interp([(0.2, 0.34), (1.2, 0.24), (2.6, 0.10), (5.3, 0.07)], s)
bw_thick = lambda s: interp([(0.2, 0.30), (1.2, 0.24), (3.0, 0.08), (5.3, BULWARK_T)], s)
bw_rake = lambda s: 0.75 * max(0.0, 1 - (s - 0.2) / 2.4) ** 1.5
bw_inner = lambda s: max(0.0, outer_w(s) * (1 - bw_lean(s)) - bw_thick(s))

def build_bow_bulwarks():
    me = Mesh()
    S = [0.2 + (5.3 - 0.2) * i / 50 for i in range(51)]
    def levels(s):
        zd = interp(ZD, s)
        top = max(zd + 0.1, interp(BOW_TOP, s))
        lo = min(top, max(zd, interp(BAND_LO, s)))
        hi = min(top, max(lo, interp(BAND_HI, s)))
        z = [zd + (lo - zd) * k / 3 for k in range(3)] + [lo + (hi - lo) * k / 3 for k in range(3)] + [hi + (top - hi) * k / 3 for k in range(4)]
        return z, zd, top
    def outer(sg, s, z, zd, top):
        f = (z - zd) / (top - zd)
        return (X(s + bw_rake(s) * f), sg * outer_w(s) * (1 - bw_lean(s) * f ** 1.4), z)
    def inner(sg, s, zd, top, upper):
        return (X(s + (bw_rake(s) if upper else 0)), sg * bw_inner(s), top - 0.02 if upper else zd)
    for sg in (-1, 1):
        for a, b in zip(S, S[1:]):
            (la, za, ta), (lb, zb, tb) = levels(a), levels(b)
            for k in range(len(BAND_COL)):
                if abs(la[k + 1] - la[k]) + abs(lb[k + 1] - lb[k]) > 0.003:
                    me.quad([outer(sg, a, la[k], za, ta), outer(sg, b, lb[k], zb, tb), outer(sg, b, lb[k + 1], zb, tb), outer(sg, a, la[k + 1], za, ta)], BAND_COL[k])
            oa, ob = outer(sg, a, ta, za, ta), outer(sg, b, tb, zb, tb)
            me.quad([oa, ob, inner(sg, b, zb, tb, True), inner(sg, a, za, ta, True)], WHITE)                       # top: the thickness
            me.quad([inner(sg, a, za, ta, False), inner(sg, a, za, ta, True), inner(sg, b, zb, tb, True), inner(sg, b, zb, tb, False)], WHITE)
            me.rod(oa, ob, 0.04, WHITE, seg=8)                                                                    # cap rail
        la, za, ta = levels(S[0])
        face = [inner(sg, S[0], za, ta, False)] + [outer(sg, S[0], z, za, ta) for z in sorted(set(la))] + [inner(sg, S[0], za, ta, True)]
        me.quad(face, WHITE)                                                                                      # raked nose face
    bmesh.ops.remove_doubles(me.bm, verts=me.bm.verts, dist=0.001)
    return me.make("SHELL_BOW_BULWARK", D1, part="superstructure")

def build_trunk():
    me = Mesh()
    S = sorted({5.3 + (12.35 - 5.3) * i / 60 for i in range(61)} | {5.9, 9.95, 10.0})
    for a, b in zip(S, S[1:]):
        (la, za, ta), (lb, zb, tb) = trunk_levels(a), trunk_levels(b)
        wa, wb = house_w(a), house_w(b)
        taper = lambda z, z0, z1: 1 - 0.09 * ((z - z0) / (z1 - z0)) ** 2
        for sg in (-1, 1):
            for k in range(len(BAND_COL)):
                p = [(X(a), sg * wa * taper(la[k], za, ta), la[k]), (X(b), sg * wb * taper(lb[k], zb, tb), lb[k]),
                     (X(b), sg * wb * taper(lb[k + 1], zb, tb), lb[k + 1]), (X(a), sg * wa * taper(la[k + 1], za, ta), la[k + 1])]
                if abs(la[k + 1] - la[k]) + abs(lb[k + 1] - lb[k]) > 0.003:
                    me.quad(p, BAND_COL[k])
        # roof, except under the wheelhouse where the trunk stays open
        if (a + b) / 2 > 9.97:
            me.quad([(X(a), -wa * 0.91, ta), (X(a), wa * 0.91, ta), (X(b), wb * 0.91, tb), (X(b), -wb * 0.91, tb)], WHITE)
    w = house_w(12.35)
    me.quad([(X(12.35), -w, interp(ZD, 12.35)), (X(12.35), w, interp(ZD, 12.35)), (X(12.35), w * 0.91, 4.7), (X(12.35), -w * 0.91, 4.7)], TEAL)
    bmesh.ops.remove_doubles(me.bm, verts=me.bm.verts, dist=0.001)
    return me.make("SHELL_TRUNK", D1, part="superstructure")

build_trunk()
build_bow_bulwarks()

me = Mesh()
for sg in (-1, 1):   # side windows of the aft passenger house
    y = lambda z: sg * (house_w(11.0) * (1 - 0.09 * ((z - 2.7) / 2.0) ** 2) + 0.02)
    me.quad([(X(10.25), y(3.3), 3.3), (X(12.0), y(3.3), 3.3), (X(12.0), y(4.05), 4.05), (X(10.35), y(4.05), 4.05)], GLASS)
me.make("WINDOWS_TRUNK", D1, part="windows")
me = Mesh()
me.box((X(12.37), 0.0, 3.5), (0.05, 0.75, 1.55), DARK)
me.make("DOOR_AFT", D1, part="doors")

# ------------------------------------------------------------------ wheelhouse (D02)
# stations: s, lower half-width, upper half-width, top z
WH = [(5.3, 1.82, 1.62, 4.42), (6.75, 1.82, 1.50, 5.8), (9.2, 1.86, 1.55, 5.85), (9.95, 1.86, 1.55, 5.78)]
SILL = 4.45

def wh_ring(s, w0, w1, zt):
    zs = min(SILL, zt - 0.02)
    return [(X(s), -w0, 3.8), (X(s), -w0, zs), (X(s), -w1, zt), (X(s), w1, zt), (X(s), w0, zs), (X(s), w0, 3.8)]

me = Mesh()
R = [wh_ring(*st) for st in WH]
for i in range(len(R) - 1):
    for j in (0, 1, 3, 4):
        me.quad([R[i][j], R[i + 1][j], R[i + 1][j + 1], R[i][j + 1]], WHITE)
me.quad([R[-1][0], R[-1][5], R[-1][4], R[-1][3], R[-1][2], R[-1][1]], WHITE)

DOOR_S = 6.2
SILL_Z = interp(ZD, 5.8)

def screen_z(s):
    a, b = WH[0], WH[1]
    return a[3] + (b[3] - a[3]) * (s - a[0]) / (b[0] - a[0])

def screen_pt(y, t, lift=0.025):
    a, b = WH[0], WH[1]
    s = a[0] + (b[0] - a[0]) * t
    return (X(s) + lift, y, screen_z(s) + lift)

def screen_w(t):
    return WH[0][2] + (WH[1][2] - WH[0][2]) * t

for sg in (-1, 1):
    me.quad([screen_pt(sg * DOOR_HW, 0, 0), screen_pt(sg * screen_w(0), 0, 0), screen_pt(sg * screen_w(1), 1, 0), screen_pt(sg * DOOR_HW, 1, 0)], WHITE)
    me.quad([(X(5.3), sg * DOOR_HW, SILL_Z), (X(5.3), sg * house_w(5.3), SILL_Z), (X(5.3), sg * WH[0][1], 3.8), (X(5.3), sg * DOOR_HW, 3.8)], WHITE)
    me.quad([(X(5.3), sg * DOOR_HW, 3.8), (X(5.3), sg * WH[0][1], 3.8), (X(5.3), sg * WH[0][2], WH[0][3]), (X(5.3), sg * DOOR_HW, WH[0][3])], WHITE)
    # cheeks of the door recess
    me.quad([(X(5.3), sg * DOOR_HW, SILL_Z), (X(DOOR_S), sg * DOOR_HW, SILL_Z), (X(DOOR_S), sg * DOOR_HW, screen_z(DOOR_S)), (X(5.3), sg * DOOR_HW, WH[0][3])], CONSOLE)
me.quad([(X(DOOR_S), -DOOR_HW, screen_z(DOOR_S)), (X(DOOR_S), DOOR_HW, screen_z(DOOR_S)), (X(WH[1][0]), DOOR_HW, WH[1][3]), (X(WH[1][0]), -DOOR_HW, WH[1][3])], WHITE)
me.make("SHELL_WHEELHOUSE", D2, part="superstructure")

me = Mesh()   # centre door: teal frame, white leaf with a window, hatch hood swung open above it
top = screen_z(DOOR_S) - 0.02
for sg in (-1, 1):
    me.box((X(DOOR_S), sg * (DOOR_HW - 0.05), (SILL_Z + top) / 2), (0.09, 0.1, top - SILL_Z), CONSOLE)
me.box((X(DOOR_S), 0, top - 0.04), (0.09, 2 * DOOR_HW, 0.1), CONSOLE)
me.box((X(DOOR_S + 0.02), 0, SILL_Z + 0.9), (0.05, 0.8, 1.8), WHITE)
me.box((X(DOOR_S - 0.012), 0, SILL_Z + 1.35), (0.012, 0.56, 0.6), GLASS)
me.box((X(DOOR_S - 0.012), 0, (SILL_Z + 1.86 + top - 0.1) / 2), (0.012, 0.76, max(0.05, top - 0.1 - SILL_Z - 1.86)), GLASS)
me.box((X(DOOR_S - 0.05), -0.28, SILL_Z + 0.95), (0.05, 0.05, 0.16), METAL)
me.make("DOOR_WHEELHOUSE_CENTRE", D2, part="doors")
me = Mesh()
hinge, tip = Vector((X(6.72), 0, 5.83)), Vector((X(5.55), 0, 5.72))
d = tip - hinge
me.box(tuple((hinge + tip) / 2), (d.length, 1.04, 0.07), WHITE, rot=(0, -math.atan2(d.z, d.x), 0))
for sg in (-1, 1):
    me.rod((X(5.8), sg * 0.46, 5.72), (X(5.75), sg * 0.52, screen_z(5.75)), 0.018, METAL, seg=6)
me.make("HATCH_HOOD", D2, part="roof")
me = Mesh()
me.quad([R[0][2], R[1][2], (X(WH[1][0]), -DOOR_HW, WH[1][3]), (X(5.3), -DOOR_HW, WH[0][3])], WHITE) if False else None
for i in (1, 2):
    me.quad([R[i][2], R[i + 1][2], R[i + 1][3], R[i][3]], WHITE)
# roof slab with rounded corners and a visible eave
outline = [(6.62, 1.36), (6.78, 1.56), (7.1, 1.64), (9.7, 1.66), (10.0, 1.55), (10.12, 1.3)]
ring = [(s_, y) for s_, y in outline] + [(s_, -y) for s_, y in reversed(outline)]
top_v = [(X(s_), y, 5.93) for s_, y in ring]
bot_v = [(X(s_), y, 5.84) for s_, y in ring]
me.quad(top_v, WHITE)
me.quad(list(reversed(bot_v)), WHITE)
for k in range(len(ring)):
    j = (k + 1) % len(ring)
    me.quad([top_v[k], bot_v[k], bot_v[j], top_v[j]], WHITE)
me.make("ROOF_WHEELHOUSE", D2, part="roof")

me = Mesh()
for sg in (-1, 1):
    lo, hi = 0.62, lambda t: screen_w(t) - 0.14
    me.quad([screen_pt(sg * lo, 0.14), screen_pt(sg * hi(0.14), 0.14), screen_pt(sg * hi(0.88), 0.88), screen_pt(sg * lo, 0.88)], GLASS)

def side_pt(sg, s, z):
    for a, b in zip(WH, WH[1:]):
        if a[0] <= s <= b[0]:
            t = (s - a[0]) / (b[0] - a[0])
            w0, w1, zt = (a[k] + (b[k] - a[k]) * t for k in (1, 2, 3))
            f = max(0.0, min(1.0, (z - SILL) / max(0.01, zt - SILL)))
            return (X(s), sg * (w0 + (w1 - w0) * f + 0.02), z)

for sg in (-1, 1):
    me.quad([side_pt(sg, 5.95, 4.58), side_pt(sg, 6.75, 4.58), side_pt(sg, 6.75, 5.55), side_pt(sg, 6.45, 5.3)], GLASS)
    me.quad([side_pt(sg, 6.85, 4.58), side_pt(sg, 8.95, 4.7), side_pt(sg, 9.5, 5.5), side_pt(sg, 6.85, 5.58)], GLASS)
me.make("WINDOWS_WHEELHOUSE", D2, part="windows")

# roof equipment: searchlight, mast, radar, antennas, flag, liferafts
def equipment(eid, name, kind, parent, me, **kw):
    return me.make(eid, parent, part="equipment", equipment_id=eid, equipment_name=name, kind=kind, **kw)

me = Mesh()
me.rod((X(7.1), -0.55, 5.9), (X(7.1), -0.55, 6.45), 0.07, WHITE)
me.rod((X(6.85), -0.55, 6.62), (X(7.3), -0.55, 6.62), 0.22, WHITE, r2=0.16, seg=16)
me.rod((X(6.84), -0.55, 6.62), (X(6.86), -0.55, 6.62), 0.19, GLASS, seg=16)
equipment("EQ_SEARCHLIGHT", "Searchlight", "light", D2, me)
me = Mesh()
me.rod((X(8.9), 0.15, 5.9), (X(9.45), 0.15, 7.75), 0.08, WHITE)
me.rod((X(9.7), 0.15, 5.9), (X(9.3), 0.15, 7.2), 0.05, WHITE)
me.rod((X(9.25), -0.65, 7.0), (X(9.25), 0.95, 7.0), 0.035, WHITE)
me.rod((X(8.5), 0.15, 6.55), (X(9.1), 0.15, 6.55), 0.04, WHITE)
me.ball((X(8.6), 0.15, 6.72), 0.3, WHITE, (1, 1, 0.45))
me.ball((X(9.46), 0.15, 7.84), 0.1, RADAR)
me.ball((X(9.25), -0.65, 7.1), 0.08, FLAGR)
equipment("EQ_RADAR_MAST", "Radar Mast", "mast", D2, me)
me = Mesh()
for s_, y, h in ((8.2, -1.35, 1.5), (9.8, -1.3, 1.9), (9.8, 1.3, 1.7), (7.6, 1.2, 1.1)):
    me.rod((X(s_), y, 5.9), (X(s_), y, 5.9 + h), 0.018, DARK, seg=6)
me.box((X(9.43), 0.7, 6.8), (0.42, 0.02, 0.13), FLAGR)
me.box((X(9.43), 0.7, 6.67), (0.42, 0.02, 0.13), WHITE)
me.make("ANTENNAS_FLAG", D2, part="detail")
for sg, nm, lab in ((1, "PS", "Port"), (-1, "SB", "Stbd")):
    me = Mesh()
    me.rod((X(10.5), sg * 1.45, 5.12), (X(11.55), sg * 1.45, 5.12), 0.33, WHITE, seg=18)
    for s_ in (10.75, 11.3):
        me.torus((X(s_), sg * 1.45, 5.12), 0.33, 0.025, DARK, axis="X")
        me.box((X(s_), sg * 1.45, 4.78), (0.1, 0.5, 0.14), DARK)
    equipment("EQ_LIFERAFT_" + nm, f"Liferaft Canister ({lab})", "safety", D1, me)

for nm in ("EQ_SEARCHLIGHT", "EQ_RADAR_MAST", "ANTENNAS_FLAG"):   # roof gear fades with the roof when looking inside
    col.objects[nm]["fade"] = "shell"

# ------------------------------------------------------------------ wheelhouse interior (as in the bridge photo)
me = Mesh()
for sg in (-1, 1):
    me.box((X(6.45), sg * 1.06, 4.2), (0.5, 1.02, 0.8), CONSOLE)
    me.box((X(6.52), sg * 1.06, 4.65), (0.42, 1.0, 0.08), CONSOLE, rot=(0, -0.45, 0))
    me.box((X(6.62), sg * 1.06, 3.77), (0.8, 1.06, 0.06), BEIGE)
for k in range(3):                                           # steps from the door sill up to the wheelhouse floor
    me.box((X(6.38 + k * 0.25), 0, 3.08 + (k + 1) * 0.23), (0.26, 0.92, 0.06), WOOD)
me.box((X(7.0), -1.55, 4.25), (0.75, 0.4, 0.9), BEIGE)       # starboard cabinet
me.box((X(8.9), -1.46, 4.3), (1.6, 0.3, 1.0), BEIGE)
me.make("CONSOLE_AND_CABINETS", D2, part="furniture")
me = Mesh()
me.box((X(6.6), 0.82, 4.98), (0.14, 0.52, 0.5), BLACK)
me.torus((X(6.675), 0.82, 4.98), 0.17, 0.008, RADAR, axis="X")
me.torus((X(6.675), 0.82, 4.98), 0.09, 0.006, RADAR, axis="X")
me.box((X(6.678), 0.82, 5.05), (0.004, 0.006, 0.15), RADAR)
equipment("EQ_RADAR_DISPLAY", "Radar Display", "navigation", D2, me)
me = Mesh()
me.box((X(6.45), 1.34, 4.93), (0.12, 0.4, 0.34), METAL)
me.box((X(6.517), 1.36, 4.93), (0.01, 0.28, 0.24), SCREEN)
equipment("EQ_GPS_PLOTTER", "GPS Chart Plotter", "navigation", D2, me)
me = Mesh()
for y, z in ((0.72, 4.72), (1.08, 4.72), (-0.75, 4.72), (-1.1, 4.7), (1.4, 4.72)):
    me.box((X(6.62), y, z), (0.07, 0.27, 0.17), BLACK, rot=(0, -0.35, 0))
    me.box((X(6.66), y - 0.03, z + 0.012), (0.008, 0.15, 0.1), SCREEN, rot=(0, -0.35, 0))
equipment("EQ_INSTRUMENTS", "Engine & Navigation Instruments", "navigation", D2, me)
me = Mesh()
me.box((X(7.36), -1.45, 4.6), (0.02, 0.16, 0.2), FLAGR)
equipment("EQ_FIRE_PANEL", "Fire Alarm Panel", "safety", D2, me)
me = Mesh()
for y in (0.85, -0.85):
    me.rod((X(7.55), y, 3.85), (X(7.55), y, 4.2), 0.07, METAL)
    me.box((X(7.55), y, 4.26), (0.48, 0.52, 0.12), SEAT)
    me.box((X(7.82), y, 4.62), (0.11, 0.52, 0.68), SEAT)
me.torus((X(6.85), 0.85, 4.55), 0.19, 0.025, DARK, axis="X")
equipment("EQ_HELM", "Helm Seats & Wheel", "navigation", D2, me)

# ------------------------------------------------------------------ foredeck: rails, searchlight stand, bollards
def rail(me, path, h, top, post, mid=True, every=1.1):
    for a, b in zip(path, path[1:]):
        a, b = Vector(a), Vector(b)
        up = Vector((0, 0, h))
        me.rod(a + up, b + up, 0.032, top, seg=7)
        if mid:
            me.rod(a + up * 0.55, b + up * 0.55, 0.022, post, seg=6)
        n = max(1, round((b - a).length / every))
        for k in range(n + 1):
            p = a.lerp(b, k / n)
            me.rod(p, p + up, 0.025, post, seg=6)

def u_rail(me, pts, h=1.0, r=0.14):
    """yellow top rail with rounded ends and black bands, white stanchions"""
    top = [Vector(p) + Vector((0, 0, h)) for p in pts]
    start = top[0] + (top[1] - top[0]).normalized() * r
    end = top[-1] + (top[-2] - top[-1]).normalized() * r
    line = [Vector(pts[0]), top[0] - Vector((0, 0, r)), top[0].lerp(start, 0.3) - Vector((0, 0, r * 0.3)), start, *top[1:-1], end,
            top[-1].lerp(end, 0.3) - Vector((0, 0, r * 0.3)), top[-1] - Vector((0, 0, r)), Vector(pts[-1])]
    for a, b in zip(line, line[1:]):
        me.rod(a, b, 0.034, YELLOW, seg=8)
    for a, b in zip(top, top[1:]):
        me.rod(a.lerp(b, 0.42), a.lerp(b, 0.58), 0.038, BLACK, seg=8)
    for p, q in zip(pts[1:-1], top[1:-1]):
        me.rod(p, q, 0.025, WHITE, seg=6)
    for a, b in zip(pts, pts[1:]):
        me.rod(Vector(a) + Vector((0, 0, h * 0.55)), Vector(b) + Vector((0, 0, h * 0.55)), 0.02, WHITE, seg=6)

me = Mesh()
for sg in (-1, 1):
    u_rail(me, [(X(s_), sg * max(0.14, bw_inner(s_) - 0.09), interp(ZD, s_)) for s_ in (0.95, 1.5, 2.05)])
    u_rail(me, [(X(s_), sg * (bw_inner(s_) - 0.09), interp(ZD, s_)) for s_ in (2.25, 3.05, 3.9)], h=1.08)
me.make("RAILING_BOW", D1, part="railing")
me = Mesh()
me.rod((X(2.15), 0.35, interp(ZD, 2.15)), (X(2.15), 0.35, 4.15), 0.07, RAILG)
me.rod((X(2.0), 0.35, 4.25), (X(2.37), 0.35, 4.25), 0.17, RAILG, r2=0.1, seg=14)
equipment("EQ_FOREDECK_LAMP", "Foredeck Floodlight", "light", D1, me)
me = Mesh()
for k in range(3):
    me.torus((X(1.85), -0.1, interp(ZD, 1.85) + 0.06 + k * 0.07), 0.24 - k * 0.03, 0.04, WOOD, axis="Z")
me.make("ROPE_COIL", D1, part="detail")
me = Mesh()
for s_, sg in ((2.6, -1), (2.6, 1), (19.4, -1), (19.4, 1)):
    y = sg * (hb(s_) - (0.1 if s_ < 6 else 0.25))
    for d in (-0.14, 0.14):
        me.rod((X(s_) + d, y, interp(ZD, s_)), (X(s_) + d, y, interp(ZD, s_) + 0.32), 0.065, METAL)
equipment("EQ_BOLLARDS", "Mooring Bollards", "mooring", D1, me)
me = Mesh()
for s_, y, z in ((1.7, -(bw_inner(1.7) - 0.17), 3.75), (12.75, 2.2, 3.25), (18.6, -2.25, 3.25)):
    me.torus((X(s_), y, z), 0.27, 0.075, ORANGE, axis="Y")
me.make("LIFEBUOYS", D1, part="detail")

# ------------------------------------------------------------------ aft working deck
DK = lambda s_: interp(ZD, s_)
me = Mesh()
for sg in (-1, 1):
    rail(me, [(X(s_), sg * (hb(s_) - 0.15), DK(s_)) for s_ in (12.6, 14.5, 16.6, 18.8)], 0.95, TEAL, TEAL)
me.make("RAILING_AFT", D1, part="railing")

me = Mesh()   # yellow / black goalpost frames
def striped(a, b, r=0.075, seg_len=0.42):
    a, b = Vector(a), Vector(b)
    n = max(1, round((b - a).length / seg_len))
    for k in range(n):
        me.rod(a.lerp(b, k / n), a.lerp(b, (k + 1) / n), r, YELLOW if k % 2 == 0 else BLACK, seg=10)
for s_ in (13.0, 14.1):
    for sg in (-1, 1):
        striped((X(s_), sg * 1.35, DK(s_)), (X(s_), sg * 1.35, 6.45))
        striped((X(s_), sg * 1.35, 6.45), (X(s_), sg * 1.05, 6.75))
    striped((X(s_), -1.05, 6.75), (X(s_), 1.05, 6.75))
for sg in (-1, 1):
    striped((X(13.0), sg * 1.05, 6.75), (X(14.1), sg * 1.05, 6.75), r=0.055)
equipment("EQ_TRANSFER_FRAME", "Personnel Transfer Frame", "deck structure", D1, me)

me = Mesh()   # canopy
for s_ in (14.7, 17.2):
    for sg in (-1, 1):
        me.rod((X(s_), sg * 1.9, DK(s_)), (X(s_), sg * 1.9, 4.75), 0.045, WHITE)
me.box((X(14.9), 0, 4.8), (5.0, 4.1, 0.08), TEAL)
equipment("EQ_CANOPY", "Aft Deck Canopy", "deck structure", D1, me, smooth=False) if False else equipment("EQ_CANOPY", "Aft Deck Canopy", "deck structure", D1, me)

me = Mesh()
for s_, y in ((17.0, 0.95), (17.0, -0.2), (17.95, 0.45)):
    me.rod((X(s_), y, DK(s_)), (X(s_), y, DK(s_) + 0.95), 0.45, ORANGE, seg=18)
    me.rod((X(s_), y, DK(s_) + 0.95), (X(s_), y, DK(s_) + 1.05), 0.2, ORANGE, seg=12)
equipment("EQ_DECK_TANKS", "Orange Deck Drums", "deck cargo", D1, me)
me = Mesh()
me.box((X(18.9), -0.9, DK(18.9) + 0.65), (0.8, 1.1, 1.3), RAILG)
rail(me, [(X(18.4), -1.55, DK(18.9)), (X(19.4), -1.55, DK(18.9)), (X(19.4), -0.25, DK(18.9))], 1.25, YELLOW, YELLOW, mid=False)
equipment("EQ_DECK_LOCKER", "Deck Locker", "storage", D1, me)
me = Mesh()
for sg in (-1, 1):
    me.box((X(15.0), sg * 0.9, DK(15) + 0.09), (1.9, 1.35, 0.18), RAILG)
equipment("EQ_ENGINE_HATCHES", "Engine Room Hatches", "access", D1, me)
me = Mesh()
for k in range(9):
    me.box((X(19.95 + k * 0.1), 0, DK(20) + 0.14), (0.035, 4.4, 0.05), METAL)
for k in range(10):
    me.box((X(20.35), -2.2 + k * 4.4 / 9, DK(20) + 0.1), (0.9, 0.035, 0.05), METAL)
rail(me, [(X(20.75), -2.2, DK(20)), (X(20.75), 2.2, DK(20))], 0.5, TEAL, TEAL, mid=False)
equipment("EQ_STERN_PLATFORM", "Stern Grating Platform", "access", D1, me)

# ------------------------------------------------------------------ lower deck rooms + fit-out (D00)
def hull_hw_at(s, z):
    bottom, top = section(s)
    line = bottom + top[1:]
    if z <= line[0][1]:
        return 0.0
    for (y0, z0), (y1, z1) in zip(line, line[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
    return line[-1][0]

def footprint(r):
    """room outline (CCW), pulled in where the hull narrows below the floor"""
    s0, s1 = r["s"]
    y0, y1 = r["y"]
    if r["deck"] != "DECK_00_LOWER":
        return [(X(s1), y0), (X(s0), y0), (X(s0), y1), (X(s1), y1)]
    S = [s0 + (s1 - s0) * k / 6 for k in range(7)]
    lim = {s_: max(0.2, hull_hw_at(s_, r["z0"]) - 0.08) for s_ in S}
    low = [(X(s_), max(y0, -lim[s_])) for s_ in reversed(S)]
    high = [(X(s_), min(y1, lim[s_])) for s_ in S]
    return low + high

for r in GA["rooms"]:
    me = Mesh()
    z = r["z0"]
    cm = ROOM_MATS[r["category"]]
    wheel = r["deck"] == "DECK_02_WHEELHOUSE"
    h, t = (0.12, 0.06) if wheel else (1.0, 0.07)
    if z > DZ["DECK_00_LOWER"] and not wheel:   # sunken passenger room: coaming up to main deck level
        h = 0.5
    poly = footprint(r)
    me.quad([(x, y, z + 0.06) for x, y in poly], FLOOR)
    for k in range(len(poly)):
        (ax, ay), (bx, by) = poly[k], poly[(k + 1) % len(poly)]
        ln = math.hypot(bx - ax, by - ay)
        if ln > 0.02:
            ang = math.atan2(by - ay, bx - ax)
            me.box(((ax + bx) / 2 - math.sin(ang) * t / 2, (ay + by) / 2 + math.cos(ang) * t / 2, z + 0.06 + h / 2), (ln, t, h), cm, rot=(0, 0, ang))
    me.make(r["id"], decks[r["deck"]], part="room", room_id=r["id"], room_name=r["name"], deck=r["deck"], category=r["category"], function=r["function"])

Z = DZ["DECK_00_LOWER"] + 0.06
me = Mesh()
for sg in (-1, 1):                                                   # bunks
    me.box((X(5.98), sg * 1.12, Z + 0.28), (1.55, 0.7, 0.3), SEAT)
    me.box((X(5.35), sg * 1.12, Z + 0.48), (0.28, 0.6, 0.12), WHITE)
me.box((X(7.35), -1.6, Z + 0.05), (0.7, 0.7, 0.1), METAL)           # shower tray
me.box((X(7.4), 1.65, Z + 0.22), (0.4, 0.5, 0.42), WHITE)           # WC
me.box((X(8.85), -1.78, Z + 0.45), (1.85, 0.45, 0.9), BEIGE)        # galley counter
me.box((X(8.4), -1.76, Z + 0.92), (0.45, 0.34, 0.05), METAL)
for dx in (-0.12, 0.12):
    me.rod((X(9.4) + dx, -1.76, Z + 0.9), (X(9.4) + dx, -1.76, Z + 0.95), 0.1, BLACK)
me.box((X(8.85), 1.2, Z + 0.68), (0.55, 0.9, 0.07), WOOD)           # mess table
me.rod((X(8.85), 1.2, Z), (X(8.85), 1.2, Z + 0.66), 0.06, METAL)
for s_ in (8.2, 9.5):
    me.box((X(s_), 1.2, Z + 0.28), (0.42, 1.1, 0.14), SEAT)
PZ = next(r["z0"] for r in GA["rooms"] if r["id"] == "RM_PASSENGER") + 0.06
lower_furn, me = me, Mesh()          # passenger fit-out is its own mesh: it lifts with the main deck
for s_ in (10.35, 10.95, 11.55):                                    # six passenger seats
    for y in (-1.45, -0.72):
        me.box((X(s_), y, PZ + 0.34), (0.42, 0.55, 0.14), SEAT)
        me.box((X(s_ + 0.24), y, PZ + 0.68), (0.1, 0.55, 0.64), SEAT)
me.box((X(10.85), 1.52, PZ + 0.28), (1.65, 0.48, 0.3), SEAT)         # L bench
me.box((X(11.55), 0.85, PZ + 0.28), (0.44, 0.9, 0.3), SEAT)
me.box((X(10.9), 0, PZ - 0.03), (1.95, 0.6, 0.06), FLOOR)             # aisle
me.box((X(12.0), 0, PZ + 0.15), (0.2, 0.6, 0.28), WOOD)               # step up to the aft door
me.make("FURN_PASSENGER", D1, part="furniture")
me = lower_furn
for k in range(5):                                                  # stairs: lower deck up to the passenger room
    top = Z + (PZ - Z) * (k + 1) / 5
    me.box((X(9.05 + k * 0.19), 0, (Z + top) / 2), (0.19, 0.55, top - Z), WOOD)
me.box((X(4.35), 0, Z + 0.25), (0.7, 0.75, 0.45), DARK)                # stores
me.make("FURN_LOWER", D0, part="furniture")

for sg, nm, lab in ((1, "PS", "Port"), (-1, "SB", "Stbd")):
    me = Mesh()
    me.box((X(13.55), sg * 1.0, 1.35), (1.8, 0.72, 0.55), METAL)
    me.box((X(13.55), sg * 1.0, 1.72), (1.45, 0.45, 0.22), RAILG)
    for k in range(6):
        me.rod((X(12.95 + k * 0.24), sg * 1.0, 1.8), (X(12.95 + k * 0.24), sg * 1.0, 1.96), 0.07, DARK)
    me.box((X(14.65), sg * 1.0, 1.28), (0.5, 0.5, 0.45), DARK)
    equipment("EQ_MAIN_ENGINE_" + nm, f"Main Engine ({lab})", "engine", D0, me)
    me = Mesh()
    me.rod((X(14.9), sg * 1.0, 1.2), (X(19.25), sg * 1.0, 0.42), 0.055, METAL)
    me.rod((X(19.2), sg * 1.0, 0.43), (X(19.5), sg * 1.0, 0.38), 0.11, METAL, r2=0.04)
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        me.ball((X(19.3), sg * 1.0 + math.cos(a) * 0.22, 0.43 + math.sin(a) * 0.22), 0.2, YELLOW, (0.18, 0.7 + 0.5 * abs(math.cos(a)), 0.7 + 0.5 * abs(math.sin(a))))
    equipment("EQ_PROPELLER_" + nm, f"Shaft & Propeller ({lab})", "propulsion", D0, me)
    me = Mesh()
    me.box((X(19.95), sg * 1.0, 0.5), (0.42, 0.07, 0.75), DARK)
    me.rod((X(19.9), sg * 1.0, 0.85), (X(19.9), sg * 1.0, 1.45), 0.05, METAL)
    equipment("EQ_RUDDER_" + nm, f"Rudder ({lab})", "steering", D0, me)
    me = Mesh()
    me.box((X(17.75), sg * 1.05, 1.42), (1.7, 0.95, 0.66), ROOM_MATS["tank"])
    equipment("EQ_FW_TANK_" + nm, f"Fresh Water Tank ({lab})", "tank", D0, me)
me = Mesh()
me.box((X(10.92), 0, 1.43), (1.9, 2.8, 1.34), DARK)
equipment("EQ_FUEL_TANK", "Fuel Tank (below passenger floor)", "tank", D0, me)

# the photos show a lower, sleeker wheelhouse than a straight read of the profile: squash everything above its floor
FLOOR_Z, SQUASH = DZ["DECK_02_WHEELHOUSE"], 0.83
for o in D2.children:
    if o.type == "MESH":
        for v in o.data.vertices:
            if v.co.z > FLOOR_Z:
                v.co.z = FLOOR_Z + (v.co.z - FLOOR_Z) * SQUASH

empty("HOTSPOTS", root)
empty("CAMERA_TARGETS", root)

# ------------------------------------------------------------------ save + export + preview
print(f"EXPRESS_2 objects={len(col.objects)} polys={sum(len(o.data.polygons) for o in col.objects if o.type == 'MESH')}")
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "production/blender/express-2.blend"))
bpy.ops.object.select_all(action="DESELECT")
for o in col.objects:
    o.select_set(True)
glb = ROOT / "public/models/vessels/express-2.glb"
bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_extras=True, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("EXPORTED", glb.stat().st_size)

pcol = bpy.data.collections.new("PREVIEW_ONLY")
scene.collection.children.link(pcol)
sm = bpy.data.meshes.new("SEA")
bmx = bmesh.new()
bmesh.ops.create_grid(bmx, x_segments=2, y_segments=2, size=300)
bmx.to_mesh(sm); bmx.free()
sm.materials.append(mat("MAT_SEA", "#13566A", 0.0, 0.2))
sea = bpy.data.objects.new("SEA", sm); pcol.objects.link(sea); sea.location.z = WL
sun = bpy.data.objects.new("SUN", bpy.data.lights.new("SUN", "SUN")); pcol.objects.link(sun)
sun.data.energy = 3.2; sun.rotation_euler = (math.radians(48), 0, math.radians(30))
cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM")); pcol.objects.link(cam)
scene.camera = cam
w = bpy.data.worlds.new("W"); w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.35, 0.55, 0.75, 1); bg.inputs["Strength"].default_value = 0.9
scene.world = w
scene.view_settings.view_transform = "Standard"
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
    try:
        scene.render.engine = eng; break
    except TypeError:
        continue
scene.render.resolution_x, scene.render.resolution_y = 1600, 900

def shot(path, pos, look, lens, fmt="PNG"):
    cam.location = pos
    cam.data.lens = lens
    cam.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    scene.render.image_settings.file_format = fmt
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)

extra = os.environ.get("E2_SHOTS")
if extra:   # review renders matching the reference photo angles
    shot(Path(extra) / "side.png", (0, -34, 6), (0, 0, 2.8), 55)
    shot(Path(extra) / "bow.png", (24, 17, 9), (3, 0, 2.6), 55)
    shot(Path(extra) / "front.png", (30, -7, 12), (5, 0, 3.2), 80)
shot(ROOT / "production/blender/express-2-preview.png", (23, -22, 9.5), (1, 0, 2.6), 52)
shot(ROOT / "public/models/vessels/express-2-preview.webp", (23, -22, 9.5), (1, 0, 2.6), 52, "WEBP")
