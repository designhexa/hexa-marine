"""
HEXA Voyager - procedural Blender build (blockout v0.1).

Run headless:
  blender -b -P production/blender/build-voyager.py
or paste/exec inside a live Blender session (Blender MCP).

Reads  production/references/hexa-voyager-ga.json  (single source of truth)
Writes production/blender/hexa-voyager.blend
       public/models/vessels/hexa-voyager.glb
       production/blender/hexa-voyager-preview.png

Units: metres.  Blender axes: X bow(+)/stern(-), Y port(+)/stbd(-), Z up.
glTF export uses +Y up: three.js X = bow, Y = up, Z = starboard(+).
Every room / equipment / hotspot object is named with the ID used in the GA JSON and SVG.
"""
import bpy, bmesh, json, math, os
from pathlib import Path
from mathutils import Matrix, Vector

try:
    HERE = Path(__file__).resolve().parent
    ROOT = HERE.parents[1]
except NameError:
    ROOT = Path(os.environ.get("HEXA_MARINE_ROOT", "D:/Claude/hexa-marine"))
GA = json.loads((ROOT / "production/references/hexa-voyager-ga.json").read_text())
HOT = json.loads((ROOT / "public/models/vessels/hexa-voyager-hotspots.json").read_text())

DIM = GA["dimensions"]
LOA, BEAM, DEPTH, DRAFT = DIM["loa"], DIM["breadth"], DIM["depth"], DIM["draft"]
HALF = LOA / 2
DZ = GA["deckElevations"]
ST = GA["hull"]["stations"]

# ------------------------------------------------------------------ scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
col = bpy.data.collections.new("HEXA_VOYAGER")
scene.collection.children.link(col)
pcol = bpy.data.collections.new("PREVIEW_ONLY")
scene.collection.children.link(pcol)

# ------------------------------------------------------------------ materials
def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def mat(name, hexcol, metallic=0.0, rough=0.5, emit=None, double=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    r, g, bl = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
    b.inputs["Base Color"].default_value = (lin(r), lin(g), lin(bl), 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (lin(r), lin(g), lin(bl), 1)
        b.inputs["Emission Strength"].default_value = emit
    m.use_backface_culling = not double
    return m

M_NAVY = mat("MAT_HULL_NAVY", "#0B2A4A", 0.0, 0.7)
M_RED = mat("MAT_ANTIFOULING_RED", "#8B1E1E", 0.0, 0.75)
M_WHITE = mat("MAT_SUPERSTRUCTURE_WHITE", "#EEF2F5", 0.0, 0.55)
M_GREEN = mat("MAT_CARGO_DECK_GREEN", "#2E6B3A", 0.0, 0.8)
M_METAL = mat("MAT_EQUIPMENT_METAL", "#8A949C", 0.9, 0.35)
M_DARK = mat("MAT_DARK_STEEL", "#2B3238", 0.7, 0.5)
M_GLASS = mat("MAT_BRIDGE_WINDOW", "#0A1E3D", 0.1, 0.08)
M_ORANGE = mat("MAT_LIFEBOAT_ORANGE", "#E8641B", 0.0, 0.5)
M_YELLOW = mat("MAT_CRANE_YELLOW", "#E0B11C", 0.2, 0.5)
M_TEXT = mat("MAT_HULL_NAME", "#FFFFFF", 0.0, 0.5)
M_L_RED = mat("MAT_LIGHT_RED", "#FF2020", 0, 0.3, emit=6)
M_L_GREEN = mat("MAT_LIGHT_GREEN", "#20FF40", 0, 0.3, emit=6)
M_L_WHITE = mat("MAT_LIGHT_WHITE", "#FFFFFF", 0, 0.3, emit=8)
ROOM_MATS = {c: mat("MAT_ROOM_" + c.upper(), h, 0, 0.7, double=True) for c, h in {
    "accommodation": "#B9CAD6", "machinery": "#C98A3E", "tank": "#4F7C95", "storage": "#8E9AA3",
    "service": "#9FB4C2", "circulation": "#6F8798", "navigation": "#39B9D7"}.items()}

# ------------------------------------------------------------------ helpers
def Mx(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return (Matrix.Translation(loc) @ Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y")
            @ Matrix.Rotation(rot[0], 4, "X") @ Matrix.Diagonal((*scale, 1)))

def box(bm, c, s, rot=(0, 0, 0)):
    bmesh.ops.create_cube(bm, size=1.0, matrix=Mx(c, rot, s))

AX = {"X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0), "Z": (0, 0, 0)}

def cyl(bm, c, r, depth, axis="Z", sx=1.0, sy=1.0, segs=24, r2=None):
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r if r2 is None else r2,
                          depth=depth, matrix=Mx(c, AX[axis], (sx, sy, 1)))

def sphere(bm, c, r, s=(1, 1, 1)):
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r, matrix=Mx(c, (0, 0, 0), s))

def empty(name, parent=None, loc=(0, 0, 0), **props):
    o = bpy.data.objects.new(name, None)
    o.empty_display_type = "PLAIN_AXES"
    o.empty_display_size = 0.8
    o.location = loc
    col.objects.link(o)
    if parent:
        o.parent = parent
    for k, v in props.items():
        o[k] = v
    return o

def mesh_obj(name, bm, parent, materials, smooth=False, **props):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in materials:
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

def prim(name, parent, m, build, **props):
    bm = bmesh.new()
    build(bm)
    return mesh_obj(name, bm, parent, [m], **props)

def sheer_y(x):
    """hull half-breadth at main deck for arbitrary x (linear between stations)."""
    xs = [s["x"] for s in ST]
    if x <= xs[0]: return ST[0]["ring"][-1][0]
    if x >= xs[-1]: return ST[-1]["ring"][-1][0]
    for a, b in zip(ST, ST[1:]):
        if a["x"] <= x <= b["x"]:
            t = (x - a["x"]) / (b["x"] - a["x"])
            return a["ring"][-1][0] * (1 - t) + b["ring"][-1][0] * t

def hull_hw(x, z):
    def at(st):
        r = st["ring"]
        if z <= r[0][1]: return 0.0
        for (y0, z0), (y1, z1) in zip(r, r[1:]):
            if z0 <= z <= z1 and z1 > z0:
                return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
        return r[-1][0]
    for a, b in zip(ST, ST[1:]):
        if a["x"] <= x <= b["x"]:
            t = (x - a["x"]) / (b["x"] - a["x"])
            return at(a) * (1 - t) + at(b) * t
    return at(ST[-1])

# ------------------------------------------------------------------ hierarchy
root = empty("VESSEL_ROOT", vessel="HEXA Voyager", units="m", demo_data=True,
             coordinate_note="Blender X bow+, Y port+, Z up. glTF: Y up, Z=-Y_blender")
deck_empties = {}
for d, z in DZ.items():
    deck_empties[d] = empty(d, root, (0, 0, 0), deck_id=d, elevation=z)
HOTS = empty("HOTSPOTS", root)
CAMT = empty("CAMERA_TARGETS", root)

# ------------------------------------------------------------------ Stage 1: HULL (lofted, analytic smooth normals)
def _unit(v):
    L = math.sqrt(sum(c * c for c in v))
    return tuple(c / L for c in v) if L > 1e-9 else (0.0, 0.0, 1.0)

def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

HULL_PTS, HULL_N = [], []
for _s in ST:
    half = _s["ring"]
    pts = [(-y, z) for y, z in reversed(half)] + [(y, z) for y, z in half[1:]]  # SB sheer -> keel -> PS sheer
    HULL_PTS.append([(_s["x"], y, z) for y, z in pts])
_NV = len(HULL_PTS[0])
for i in range(len(ST)):
    row = []
    for j in range(_NV):
        P = HULL_PTS
        dx = _sub(P[min(i + 1, len(ST) - 1)][j], P[max(i - 1, 0)][j])
        dr = _sub(P[i][min(j + 1, _NV - 1)], P[i][max(j - 1, 0)])
        n = _unit(_cross(dr, dx))
        y, z = P[i][j][1], P[i][j][2]
        if n[1] * y + n[2] * (z - 3.5) < 0 and (abs(y) > 0.05 or z < 3.5):
            n = tuple(-c for c in n)
        row.append(n)
    HULL_N.append(row)

def hull_piece(name, i0, i1, **props):
    """loft stations i0..i1 (inclusive) into one open-top mesh; HULL / HULL_BOW / HULL_STERN share rings and normals.
    The top is left open: the main-deck plates close it, so the decks can be lifted apart in the viewer."""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in HULL_PTS[i]] for i in range(i0, i1 + 1)]
    normals = [n for i in range(i0, i1 + 1) for n in HULL_N[i]]
    nv = _NV
    for i in range(len(rings) - 1):
        for j in range(nv - 1):
            f = bm.faces.new((rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]))
            z = sum(v.co.z for v in f.verts) / 4
            f.material_index = 1 if z < DRAFT + 0.1 else 0
            f.smooth = True
    # end caps: own vertices so they stay flat
    for idx, sgn in ((i0, -1), (i1, 1)):
        cap = [bm.verts.new(p) for p in HULL_PTS[idx]]
        f = bm.faces.new(cap if sgn < 0 else list(reversed(cap)))
        f.material_index = 0
        normals += [(float(sgn), 0.0, 0.0)] * len(cap)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    o = mesh_obj(name, bm, root, [M_NAVY, M_RED], **props)
    o.data.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    return o

NS = len(ST)
I_STERN, I_BOW = int(NS * 0.15), int(NS * 0.65)   # stern = stations 0..I_STERN, midbody to I_BOW, bow I_BOW..end
hull = hull_piece("HULL", I_STERN, I_BOW, part="hull-midbody")
hull_piece("HULL_STERN", 0, I_STERN, part="stern")
hull_piece("HULL_BOW", I_BOW, NS - 1, part="bow")

def strake(name, idx, r, m, z_off=0.0):
    """half-round fender / toe strip following one hull ring point on both sides."""
    bm = bmesh.new()
    for sgn in (-1, 1):
        prof = 6
        rows = []
        for i in range(len(ST)):
            x, y, z = ST[i]["x"], ST[i]["ring"][idx][0], ST[i]["ring"][idx][1] + z_off
            if y < 0.4:
                continue
            rows.append([bm.verts.new((x, sgn * (y + r * 0.55 * math.cos(2 * math.pi * k / prof)), z + r * math.sin(2 * math.pi * k / prof))) for k in range(prof)])
        for a, b in zip(rows, rows[1:]):
            for k in range(prof):
                bm.faces.new((a[k], a[(k + 1) % prof], b[(k + 1) % prof], b[k]))
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return mesh_obj(name, bm, hull, [m], smooth=True, part="detail")
M_STRAKE = mat("MAT_FENDER_RUBBER", "#15191D", 0.0, 0.65)
strake("FENDER_STRAKE", 7, 0.16, M_STRAKE, z_off=-0.15)

# hull name (both sides)
def hull_name(side):
    cu = bpy.data.curves.new("HULL_NAME_" + side, "FONT")
    cu.body = "HEXA VOYAGER"
    cu.size = 0.95
    cu.extrude = 0.03
    cu.align_x = "CENTER"
    o = bpy.data.objects.new("HULL_NAME_" + side, cu)
    col.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    o.select_set(False)
    o.data.materials.append(M_TEXT)
    if side == "SB":
        o.rotation_euler = (math.pi / 2, 0, 0)
        o.location = (-7.0, -(BEAM / 2 + 0.01), 5.55)
    else:
        o.rotation_euler = (math.pi / 2, 0, math.pi)
        o.location = (-7.0, BEAM / 2 + 0.01, 5.55)
    o.parent = hull
    return o
try:
    hull_name("SB"); hull_name("PS")
except Exception as ex:
    print("hull name failed:", ex)

# ------------------------------------------------------------------ Stage 2: DECK structure
D00, D01, D02, D03 = (deck_empties[k] for k in ("DECK_00_TANK_TOP", "DECK_01_MAIN", "DECK_02_ACCOMMODATION", "DECK_03_BRIDGE"))

def poly_plate(name, parent, m, pts, z, th=0.12):
    bm = bmesh.new()
    top_v = [bm.verts.new((x, y, z)) for x, y in pts]
    bot_v = [bm.verts.new((x, y, z - th)) for x, y in pts]
    bm.faces.new(top_v)
    bm.faces.new(list(reversed(bot_v)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top_v[i], bot_v[i], bot_v[j], top_v[j]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return mesh_obj(name, bm, parent, [m])

def deck_outline(x0, x1, z, inset=0.0, hw_fn=None):
    xs = sorted({s["x"] for s in ST if x0 < s["x"] < x1} | {x0, x1})
    f = hw_fn or (lambda x: sheer_y(x) - inset)
    sb = [(x, -f(x)) for x in xs]
    ps = [(x, f(x)) for x in reversed(xs)]
    return sb + ps

# tank top (D00)
poly_plate("DECK_00_TANK_TOP_PLATE", D00, M_DARK, deck_outline(-31.0, 27.8, DZ["DECK_00_TANK_TOP"], hw_fn=lambda x: hull_hw(x, DZ["DECK_00_TANK_TOP"]) - 0.05), DZ["DECK_00_TANK_TOP"], 0.1)
# main deck: cargo (green) + forward deck (white-grey)
CARGO_END = 4.0
poly_plate("CARGO_DECK", D01, M_GREEN, deck_outline(-HALF, CARGO_END, DEPTH + 0.02, 0.0), DEPTH + 0.02, 0.1)
poly_plate("FORECASTLE_DECK", D01, M_WHITE, deck_outline(CARGO_END, HALF, DEPTH + 0.02, 0.0), DEPTH + 0.02, 0.1)

# bulwark (single wall polyline: stern-roller gap +-3.2 m)
path = [(-HALF, -3.2)] + [(s["x"], -s["ring"][-1][0]) for s in ST] + [(s["x"], s["ring"][-1][0]) for s in reversed(ST)] + [(-HALF, 3.2)]
th = 0.16
bh_at = lambda x: 1.1 + 0.25 * max(0.0, (-x - 18) / 14.5) ** 2 + 1.05 * max(0.0, (x - 6) / 26.5) ** 2   # bulwark rises toward bow and stern = visible sheer
pts_in = []
for i, (x, y) in enumerate(path):
    a = path[max(i - 1, 0)]; b = path[min(i + 1, len(path) - 1)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    pts_in.append((x - dy / L * th, y + dx / L * th))
bm = bmesh.new()
ov = [(bm.verts.new((x, y, DEPTH)), bm.verts.new((x, y, DEPTH + bh_at(x)))) for x, y in path]
iv = [(bm.verts.new((x, y, DEPTH)), bm.verts.new((x, y, DEPTH + bh_at(x)))) for x, y in pts_in]
for i in range(len(path) - 1):
    bm.faces.new((ov[i][0], ov[i + 1][0], ov[i + 1][1], ov[i][1]))
    bm.faces.new((iv[i][0], iv[i][1], iv[i + 1][1], iv[i + 1][0]))
    bm.faces.new((ov[i][1], ov[i + 1][1], iv[i + 1][1], iv[i][1]))
bm.faces.new((ov[0][0], ov[0][1], iv[0][1], iv[0][0]))
bm.faces.new((ov[-1][0], iv[-1][0], iv[-1][1], ov[-1][1]))
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
mesh_obj("BULWARK", bm, D01, [M_NAVY], part="bulwark")

_HH = {h["id"]: h for h in GA["houses"]}
HM, HA, HB = _HH["HS_BLOCK_MAIN"], _HH["HS_BLOCK_ACC"], _HH["HS_BLOCK_BRIDGE"]
# Superstructure: rounded shells (open top/bottom, analytic normals), floors, windows, doors, rails
def rrect(x0, x1, hw, r, seg=6):
    """rounded rectangle, CCW seen from above -> [(x, y, nx, ny)]"""
    out = []
    for cx, cy, a0 in ((x1 - r, hw - r, 0), (x0 + r, hw - r, 90), (x0 + r, -hw + r, 180), (x1 - r, -hw + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a), math.cos(a), math.sin(a)))
    return out

def loft_shell(name, parent, m, bot, top, z0, z1, **props):
    bm = bmesh.new()
    bv = [bm.verts.new((x, y, z0)) for x, y, _, _ in bot]
    tv = [bm.verts.new((x, y, z1)) for x, y, _, _ in top]
    n = len(bot)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bv[i], bv[j], tv[j], tv[i])).smooth = True
    o = mesh_obj(name, bm, parent, [m], part="superstructure", **props)
    o.data.normals_split_custom_set_from_vertices([(p[2], p[3], 0.0) for p in bot] + [(p[2], p[3], 0.0) for p in top])
    return o

def rr_plate(name, parent, m, x0, x1, hw, r, ztop, th=0.12, part="deck-floor"):
    pts = [(p[0], p[1]) for p in rrect(x0, x1, hw, r, 5)]
    o = poly_plate(name, parent, m, pts, ztop, th)
    o["part"] = part
    return o

LEAN = 0.6   # wheelhouse windows lean forward (top further forward than bottom)
loft_shell("SHELL_D01_MAIN_HOUSE", D01, M_WHITE, rrect(*HM["x"], HM["halfWidth"], 1.3), rrect(*HM["x"], HM["halfWidth"], 1.3), HM["z0"], HM["z1"])
loft_shell("SHELL_D02_ACCOMMODATION", D02, M_WHITE, rrect(*HA["x"], HA["halfWidth"], 1.1), rrect(*HA["x"], HA["halfWidth"], 1.1), HA["z0"], HA["z1"])
loft_shell("SHELL_D03_WHEELHOUSE", D03, M_WHITE, rrect(HB["x"][0], HB["x"][1], HB["halfWidth"], 1.0), rrect(HB["x"][0], HB["x"][1] + LEAN, HB["halfWidth"] + 0.12, 1.0), HB["z0"], HB["z1"])
wings = HB["wings"]
rr_plate("ACCOMMODATION_DECK_FLOOR", D02, M_WHITE, 4.0, 20.0, 5.7, 1.3, DZ["DECK_02_ACCOMMODATION"])
rr_plate("BRIDGE_DECK_FLOOR", D03, M_WHITE, 5.0, 18.0, 5.2, 1.1, DZ["DECK_03_BRIDGE"])
rr_plate("BRIDGE_WINGS_FLOOR", D03, M_WHITE, wings["x"][0], wings["x"][1] + 0.3, wings["halfWidth"], 0.9, DZ["DECK_03_BRIDGE"] + 0.12, th=0.1)
rr_plate("WHEELHOUSE_ROOF", D03, M_WHITE, HB["x"][0] - 0.3, HB["x"][1] + LEAN + 0.35, HB["halfWidth"] + 0.5, 1.2, HB["z1"] + 0.16, th=0.16, part="roof")

# windows / doors (positions computed from the flat part of each rounded wall)
def windows(name, parent, specs):
    bm = bmesh.new()
    for c, s, rot in specs:
        box(bm, c, s, rot)
    return mesh_obj(name, bm, parent, [M_GLASS], part="windows")
def side_windows(x_from, n, step, hw, z, w, h):
    return [((x_from + step * i, sgn * (hw + 0.01), z), (w, 0.06, h), (0, 0, 0)) for i in range(n) for sgn in (-1, 1)]
w1 = side_windows(6.0, 6, 2.3, HM["halfWidth"], 8.1, 1.3, 0.9)
w2 = side_windows(7.0, 6, 2.0, HA["halfWidth"], 11.1, 1.3, 0.9)
tilt = math.atan2(LEAN, HB["z1"] - HB["z0"])
zc = (HB["z0"] + HB["z1"]) / 2 + 0.2
wz = lambda x_base: x_base + LEAN * (zc - HB["z0"]) / (HB["z1"] - HB["z0"])
w3 = side_windows(9.8, 6, 1.3, HB["halfWidth"] + 0.06 * 0, zc, 1.1, 1.1)
w3 += [((wz(HB["x"][1]) + 0.02, y, zc), (0.06, 1.0, 1.1), (0, tilt, 0)) for y in (-3.0, -1.8, -0.6, 0.6, 1.8, 3.0)]
w3 += [((HB["x"][0] - 0.01, y, zc), (0.06, 1.2, 1.1), (0, 0, 0)) for y in (-3.0, 0, 3.0)]
windows("WINDOWS_D01", D01, w1); windows("WINDOWS_D02", D02, w2); windows("WINDOWS_D03", D03, w3)
def doors(name, parent, specs):
    bm = bmesh.new()
    for c, s in specs:
        box(bm, c, s)
    return mesh_obj(name, bm, parent, [M_DARK], part="doors")
doors("DOORS_D01", D01, [((3.97, y, 7.6), (0.1, 1.0, 2.1)) for y in (-2.0, 2.0)] + [((12.0, s * 5.62, 7.6), (1.0, 0.1, 2.1)) for s in (-1, 1)])
doors("DOORS_D02", D02, [((4.97, 0, 10.6), (0.1, 1.0, 2.1)), ((13.0, 5.02, 10.6), (1.0, 0.1, 2.1)), ((13.0, -5.02, 10.6), (1.0, 0.1, 2.1))])
doors("DOORS_D03", D03, [((14.0, s * 4.93, 13.6), (1.0, 0.1, 2.1)) for s in (-1, 1)])

# external stair D01 -> D02 (port, x 4.5 -> 10.5)
def build_stairs(bm):
    n = 14; rise = (DZ["DECK_02_ACCOMMODATION"] - DEPTH) / n; run = 6.0 / n
    for i in range(n):
        box(bm, (4.5 + run * (i + 0.5), 6.35, DEPTH + rise * (i + 1) - 0.04), (run, 1.0, 0.08))
    for dy in (5.85, 6.85):
        box(bm, (7.5, dy, DEPTH + 1.9), (6.4, 0.05, 0.05), rot=(0, -math.atan2(3.0, 6.0), 0))
prim("STAIRS_EXT_PS", D01, M_METAL, build_stairs, part="stairs")

# railings (round-cornered loops)
def railing(name, parent, loop, z, closed=True, h=1.0):
    bm = bmesh.new()
    segs = list(zip(loop, loop[1:] + ([loop[0]] if closed else [])))
    for a, b in segs:
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.02:
            continue
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        for hz in (h, h * 0.5):
            box(bm, (mx, my, z + hz), (L + 0.03, 0.035, 0.035), rot=(0, 0, ang))
        n = max(1, int(L / 1.8))
        for k in range(n + 1):
            t = k / n
            box(bm, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z + h / 2), (0.04, 0.04, h))
    return mesh_obj(name, bm, parent, [M_METAL], part="railing")
rr_loop = lambda x0, x1, hw, r: [(p[0], p[1]) for p in rrect(x0, x1, hw, r, 3)]
railing("RAILING_D02", D02, rr_loop(4.2, 19.8, 5.5, 1.1), DZ["DECK_02_ACCOMMODATION"])
railing("RAILING_D03", D03, rr_loop(5.3, 18.7, 5.0, 1.0), DZ["DECK_03_BRIDGE"])
railing("RAILING_WING_PS", D03, [(11, 4.8), (11, 7.2), (18.2, 7.2), (18.2, 4.8)], DZ["DECK_03_BRIDGE"] + 0.12, closed=False)
railing("RAILING_WING_SB", D03, [(11, -4.8), (11, -7.2), (18.2, -7.2), (18.2, -4.8)], DZ["DECK_03_BRIDGE"] + 0.12, closed=False)
railing("RAILING_WHEELHOUSE_ROOF", D03, rr_loop(8.0, 18.4, 5.2, 1.1), HB["z1"] + 0.24)

# ------------------------------------------------------------------ Stage 4: interior rooms (cut-away "dolls-house": floor + low walls + furniture)
M_FLOOR = mat("MAT_ROOM_FLOOR", "#D5DADF", 0.0, 0.8, double=True)
M_WOOD = mat("MAT_FURNITURE_WOOD", "#A8825A", 0.0, 0.6)
M_SOFT = mat("MAT_FURNITURE_SOFT", "#5C7384", 0.0, 0.8)
M_LIQUID = mat("MAT_TANK_LIQUID", "#2E86A8", 0.0, 0.2, double=True)

def box_mi(bm, c, s, mi):
    before = set(bm.faces)
    box(bm, c, s)
    for f in bm.faces:
        if f not in before:
            f.material_index = mi

HOUSE_OF = {"DECK_01_MAIN": (HM, 1.3), "DECK_02_ACCOMMODATION": (HA, 1.1), "DECK_03_BRIDGE": (HB, 1.0)}

def room_poly(r):
    """room footprint; corners that sit on a rounded house corner are chamfered so rooms never poke through the shell"""
    x0, x1 = r["x"]; y0, y1 = r["y"]
    i = 0.06
    x0 += i; x1 -= i; y0 += i; y1 -= i
    corners = [(x1, y0), (x1, y1), (x0, y1), (x0, y0)]          # CCW
    hs = HOUSE_OF.get(r["deck"])
    if not hs:
        return corners
    h, rad = hs
    L = rad * 0.95
    out = []
    for k, (cx, cy) in enumerate(corners):
        ext_x = abs(cx - h["x"][0]) < 0.12 or abs(cx - h["x"][1]) < 0.12
        ext_y = abs(abs(cy) - h["halfWidth"]) < 0.12
        if ext_x and ext_y:
            px, py = corners[k - 1]; nx_, ny_ = corners[(k + 1) % 4]
            dp = (px - cx, py - cy); dn = (nx_ - cx, ny_ - cy)
            lp = math.hypot(*dp); ln = math.hypot(*dn)
            out += [(cx + dp[0] / lp * L, cy + dp[1] / lp * L), (cx + dn[0] / ln * L, cy + dn[1] / ln * L)]
        else:
            out.append((cx, cy))
    return out

def point_in_poly(poly, x, y, m=0.0):
    for k in range(len(poly)):
        ax, ay = poly[k]; bx, by = poly[(k + 1) % len(poly)]
        if (bx - ax) * (y - ay) - (by - ay) * (x - ax) < m:
            return False
    return True

def prism(bm, pts, z0, th, mi):
    before = set(bm.faces)
    top = [bm.verts.new((x, y, z0 + th)) for x, y in pts]
    bot = [bm.verts.new((x, y, z0)) for x, y in pts]
    bm.faces.new(top); bm.faces.new(list(reversed(bot)))
    n = len(pts)
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((top[k], bot[k], bot[j], top[j]))
    for f in bm.faces:
        if f not in before:
            f.material_index = mi

def room_build(bm, r):
    poly = room_poly(r)
    z0 = r["z0"]; h = r["height"]
    wt = 0.12
    wh = 1.7 if r["deck"] == "DECK_00_TANK_TOP" else 1.35
    wh = min(wh, h - 0.3)
    prism(bm, poly, z0, 0.08, 1)
    for k in range(len(poly)):
        a = poly[k]; b = poly[(k + 1) % len(poly)]
        Ln = math.hypot(b[0] - a[0], b[1] - a[1])
        if Ln < 0.05:
            continue
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        # wall sits just inside the edge (CCW polygon -> inside is to the left)
        ox, oy = -math.sin(ang) * wt / 2, math.cos(ang) * wt / 2
        before = set(bm.faces)
        box(bm, ((a[0] + b[0]) / 2 + ox, (a[1] + b[1]) / 2 + oy, z0 + 0.08 + wh / 2), (Ln, wt, wh), rot=(0, 0, ang))
        for f in bm.faces:
            if f not in before:
                f.material_index = 0
    if r["category"] == "tank":
        x0, x1 = r["x"]; y0, y1 = r["y"]
        box_mi(bm, ((x0 + x1) / 2, (y0 + y1) / 2, z0 + 0.08 + 1.3), (x1 - x0 - 2 * wt - 0.16, y1 - y0 - 2 * wt - 0.16, 2.6), 2)

for r in GA["rooms"]:
    bm = bmesh.new()
    room_build(bm, r)
    mesh_obj(r["id"], bm, deck_empties[r["deck"]], [ROOM_MATS[r["category"]], M_FLOOR, M_LIQUID],
             part="room", room_id=r["id"], room_name=r["name"], deck=r["deck"], category=r["category"], function=r["function"])

# furniture (one mesh per deck)
def furniture(deck, wood_soft):
    bm = bmesh.new()
    poly_now = [None]
    def B(c, s, mi):
        pl = poly_now[0]
        if pl and not all(point_in_poly(pl, c[0] + dx * s[0] / 2, c[1] + dy * s[1] / 2, 0.05) for dx in (-1, 1) for dy in (-1, 1)):
            return
        before = set(bm.faces)
        box(bm, c, s)
        for f in bm.faces:
            if f not in before:
                f.material_index = mi
    for r in GA["rooms"]:
        if r["deck"] != deck:
            continue
        x0, x1 = r["x"]; y0, y1 = r["y"]; z = r["z0"] + 0.08
        xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
        s = 1 if y0 > 0 else -1          # far wall side relative to the corridor
        yw = y1 if s > 0 else y0
        rid = r["id"]
        poly_now[0] = room_poly(r) if r["deck"] in HOUSE_OF else None
        if "CABIN" in rid:
            B((x0 + 1.5, yw - s * 0.75, z + 0.3), (2.0, 0.95, 0.45), 1)      # bunk
            B((x0 + 0.55, yw - s * 0.75, z + 0.65), (0.1, 0.95, 0.5), 0)       # headboard
            B((x1 - 0.8, yw - s * 0.4, z + 0.4), (1.2, 0.55, 0.8), 0)          # desk
            B((x1 - 0.8, yw - s * 1.05, z + 0.25), (0.45, 0.45, 0.5), 1)       # chair
            B((x1 - 0.45, yw - s * 1.9, z + 0.95), (0.6, 0.8, 1.9), 0)         # wardrobe
            if "CAPTAIN" in rid or "CHIEF" in rid:
                B((xc, yw - s * 2.7, z + 0.25), (1.8, 0.75, 0.5), 1)           # sofa
                B((xc + 0.2, yw - s * 1.8, z + 0.2), (0.9, 0.6, 0.4), 0)       # table
        elif rid == "RM_MESS":
            for k in range(3):
                tx = x0 + 1.9 + k * 2.7
                B((tx, yc, z + 0.38), (1.8, 0.9, 0.78), 0)
                for ss in (-1, 1):
                    B((tx, yc + ss * 0.8, z + 0.22), (1.8, 0.35, 0.44), 1)
        elif rid == "RM_GALLEY":
            B((xc, y0 + 0.45, z + 0.45), (x1 - x0 - 0.6, 0.7, 0.9), 0)
            B((xc, y1 - 0.45, z + 0.45), (x1 - x0 - 0.6, 0.7, 0.9), 0)
            B((xc, yc + 0.4, z + 0.45), (1.8, 0.9, 0.9), 1)
        elif rid == "RM_STORE":
            for k in range(3):
                B((x0 + 0.8 + k * 1.4, yc, z + 1.0), (0.5, y1 - y0 - 1.0, 2.0), 0)
        elif rid == "RM_LAUNDRY":
            for k in range(3):
                B((x0 + 0.8 + k * 1.1, y1 - 0.5, z + 0.45), (0.75, 0.7, 0.9), 1)
        elif rid == "RM_WHEELHOUSE":
            B((x1 - 1.1, 0, z + 0.55), (0.9, 7.2, 1.1), 1)                    # forward console
            B((x1 - 1.6, 0, z + 1.2), (0.35, 6.0, 0.5), 0)
            for yy in (-1.3, 1.3):
                B((xc - 0.2, yy, z + 0.3), (0.6, 0.6, 0.6), 0)
                B((xc - 0.5, yy, z + 0.75), (0.12, 0.6, 0.7), 0)
        elif rid == "RM_CHART_ROOM":
            B((xc, -1.8, z + 0.45), (2.0, 1.2, 0.9), 0)
            B((x0 + 0.6, 2.8, z + 0.5), (0.6, 2.4, 1.0), 1)
        elif rid == "RM_STEERING_GEAR":
            B((xc, 0, z + 0.5), (3.0, 1.8, 1.0), 1)
            B((xc + 1.5, 0, z + 0.5), (0.7, 2.6, 0.9), 0)
    if bm.faces:
        return mesh_obj("FURN_" + deck, bm, deck_empties[deck], [M_WOOD, M_SOFT], part="furniture")
    bm.free()
for dk in DZ:
    furniture(dk, None)

# ------------------------------------------------------------------ Stage 5: equipment
E = {e["id"]: e for e in GA["equipment"]}
def deck_for(z):
    """equipment is parented to the deck whose elevation it stands on, so a deck lifts together with its equipment"""
    best = D00
    for k, ze in DZ.items():
        if z + 0.3 >= ze:
            best = deck_empties[k]
    return best
EQUIP = PROP = None

def eqprim(eid, parent, m, build, **kw):
    return prim(eid, deck_for(E[eid]["position"][2]), m, build, part="equipment", equipment_id=eid, equipment_name=E[eid]["name"], kind=E[eid]["kind"], **kw)

def winch(bm, c, w, d, h, axis="Y"):
    x, y, z = c
    box(bm, (x, y, z + 0.2), (w, d, 0.4))
    cyl(bm, (x, y, z + h * 0.6), h * 0.38, d * 0.7, axis)
    for sgn in (-1, 1):
        cyl(bm, (x, y + sgn * d * 0.36, z + h * 0.6), h * 0.52, 0.08, "Y")

eqprim("EQ_TOWING_WINCH", EQUIP, M_METAL, lambda bm: (winch(bm, E["EQ_TOWING_WINCH"]["position"], 4.0, 5.0, 2.0)))
for k in ("EQ_ANCHOR_WINCH_PS", "EQ_ANCHOR_WINCH_SB"):
    eqprim(k, EQUIP, M_METAL, lambda bm, k=k: winch(bm, E[k]["position"], 2.5, 2.2, 1.6))
eqprim("EQ_WINDLASS", EQUIP, M_METAL, lambda bm: (box(bm, (23, 0, DEPTH + 0.3), (2.4, 3.0, 0.6)), cyl(bm, (23, 1.2, DEPTH + 0.9), 0.5, 0.7, "X"), cyl(bm, (23, -1.2, DEPTH + 0.9), 0.5, 0.7, "X")))
eqprim("EQ_STERN_ROLLER", EQUIP, M_METAL, lambda bm: cyl(bm, (-31.9, 0, DEPTH - 0.1), 0.85, 6.0, "Y"))
eqprim("EQ_SHARK_JAWS", EQUIP, M_DARK, lambda bm: [box(bm, (-21.5, s * 0.9, DEPTH + 0.5), (1.2, 0.5, 1.0)) for s in (-1, 1)])
eqprim("EQ_TOWING_PINS", EQUIP, M_DARK, lambda bm: [cyl(bm, (-12.0, y, DEPTH + 0.6), 0.16, 1.2) for y in (-1.8, 1.8)])
def crane(bm):
    x, y, z = E["EQ_CRANE"]["position"]
    cyl(bm, (x, y, z + 1.5), 0.55, 3.0)
    box(bm, (x - 0.6, y, z + 3.2), (1.6, 1.0, 1.0))
    box(bm, (x - 4.2, y + 0.0, z + 4.4), (9.0, 0.5, 0.45), rot=(0, 0.28, 0))
    box(bm, (x - 8.0, y, z + 3.0), (0.4, 0.4, 2.6))
eqprim("EQ_CRANE", EQUIP, M_YELLOW, crane)
def rake(bm, base_z, k=0.2):
    for v in bm.verts:
        v.co.x -= k * (v.co.z - base_z)
def funnel(bm):
    cyl(bm, (6.0, 0, 12.5 + 2.1), 1.0, 4.2, "Z", sx=1.2, sy=1.8, r2=0.82, segs=32); rake(bm, 12.5)
def funnel_band(bm):
    cyl(bm, (6.0, 0, 12.5 + 4.05), 0.84, 0.5, "Z", sx=1.2, sy=1.8, r2=0.8, segs=32)
    cyl(bm, (6.0, 0, 12.5 + 4.3), 0.7, 0.2, "Z", sx=1.2, sy=1.8, segs=32); rake(bm, 12.5)
eqprim("EQ_FUNNEL", EQUIP, M_WHITE, funnel, smooth=True)
prim("EQ_FUNNEL_BAND", D03, M_DARK, funnel_band, part="detail", smooth=True)
eqprim("EQ_NAV_MAST", EQUIP, M_METAL, lambda bm: (cyl(bm, (14, 0, 15.3 + 3.25), 0.13, 6.5), box(bm, (14, 0, 15.3 + 4.2), (0.2, 3.6, 0.1)), box(bm, (14.3, 0, 15.3 + 5.4), (0.5, 2.2, 0.08)), box(bm, (14.0, 0, 15.3 + 2.0), (0.6, 1.4, 0.35)), cyl(bm, (14, 0, 15.3 + 6.55), 0.05, 0.5)))
def lifeboat(bm, y):
    sphere(bm, (14, y, 9.5 + 1.2), 1.0, (3.0, 1.0, 0.9))
    for dx in (-2.2, 2.2):
        box(bm, (14 + dx, y, 9.5 + 0.6), (0.2, 0.2, 1.2))
eqprim("EQ_LIFEBOAT_PS", EQUIP, M_ORANGE, lambda bm: lifeboat(bm, 6.2), smooth=True)
eqprim("EQ_LIFEBOAT_SB", EQUIP, M_ORANGE, lambda bm: lifeboat(bm, -6.2), smooth=True)
def engine(bm, c, s):
    box(bm, c, s)
    for i in range(6):
        cyl(bm, (c[0] - s[0] * 0.4 + i * s[0] * 0.16, c[1], c[2] + s[2] * 0.5 + 0.2), 0.22, 0.5)
for k in ("EQ_MAIN_ENGINE_PS", "EQ_MAIN_ENGINE_SB"):
    e = E[k]; p = e["position"]
    eqprim(k, EQUIP, M_ORANGE, lambda bm, p=p, e=e: engine(bm, (p[0], p[1], p[2] + e["size"][2] / 2 + 0.05), e["size"]))
e = E["EQ_GENSET"]; p = e["position"]
eqprim("EQ_GENSET", EQUIP, M_METAL, lambda bm: engine(bm, (p[0], p[1], p[2] + e["size"][2] / 2 + 0.05), e["size"]))
eqprim("EQ_BOW_THRUSTER", EQUIP, M_DARK, lambda bm: cyl(bm, (22.0, 0, 2.6), 0.7, 6.0, "Y"))

# bow anchors in hawse pipes
for sgn, nm in ((1, "ANCHOR_PS"), (-1, "ANCHOR_SB")):
    prim(nm, D01, M_DARK, lambda bm, sgn=sgn: (box(bm, (28.8, sgn * 1.9, 5.5), (0.9, 0.16, 1.1)), box(bm, (28.8, sgn * 1.9, 4.8), (0.9, 0.9, 0.12)), cyl(bm, (28.8, sgn * 1.9, 6.0), 0.18, 0.5, "Y")), part="detail")

# propulsion
def prop_build(bm, c):
    x, y, z = c
    cyl(bm, (x, y, z), 0.28, 1.0, "X")
    for k in range(4):
        a = k * math.pi / 2 + 0.3
        box(bm, (x - 0.05, y + math.cos(a) * 0.95, z + math.sin(a) * 0.95), (0.18, 0.35, 1.55), rot=(a - math.pi / 2, 0, 0))
    # nozzle: short wide tube (uncapped thin ring built from two cones)
    bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=1.7, radius2=1.55, depth=1.4, matrix=Mx((x - 0.1, y, z), AX["X"]))
for side, key, rud in (("PS", "EQ_PROP_PS", "EQ_RUDDER_PS"), ("SB", "EQ_PROP_SB", "EQ_RUDDER_SB")):
    c = E[key]["position"]
    o = eqprim(key, PROP, M_METAL, lambda bm, c=c: prop_build(bm, c))
    o.data.materials[0].use_backface_culling = False
    r = E[rud]["position"]
    eqprim(rud, PROP, M_DARK, lambda bm, r=r: box(bm, r, (1.6, 0.3, 3.0)))

# navigation lights
for nl in GA["navigationLights"]:
    mm = M_L_RED if nl["colour"] == "red" else M_L_GREEN if nl["colour"] == "green" else M_L_WHITE
    prim(nl["id"], deck_for(nl["position"][2]), mm, lambda bm, p=nl["position"]: sphere(bm, p, 0.18), part="light", light_id=nl["id"])

# ------------------------------------------------------------------ Stage 7: hotspots + camera targets
for h in HOT["hotspots"]:
    p = h["position"]
    empty(h["id"], HOTS, tuple(p), hotspot_id=h["id"], target=h["target"], name_display=h["name"])
for d, t in HOT["cameraTargets"].items():
    empty("CT_" + d, CAMT, tuple(t["target"]), deck=d, cam_position=json.dumps(t["position"]))

# ------------------------------------------------------------------ preview scene (not exported)
def pobj(o):
    for c in o.users_collection:
        c.objects.unlink(o)
    pcol.objects.link(o)
    return o
sea = bpy.data.meshes.new("SEA")
bmx = bmesh.new()
bmesh.ops.create_grid(bmx, x_segments=2, y_segments=2, size=300)
bmx.to_mesh(sea); bmx.free()
so = bpy.data.objects.new("SEA", sea); pcol.objects.link(so)
so.location = (0, 0, DRAFT - DRAFT)  # sea surface at draft level => z = DRAFT above keel
so.location.z = DRAFT
sm = mat("MAT_SEA", "#0F3A55", 0.0, 0.18)
sea.materials.append(sm)
sun = bpy.data.objects.new("SUN", bpy.data.lights.new("SUN", "SUN")); pcol.objects.link(sun)
sun.data.energy = 4.0; sun.rotation_euler = (math.radians(55), 0, math.radians(35))
camd = bpy.data.cameras.new("PREVIEW_CAM"); camd.lens = 38
cam = bpy.data.objects.new("PREVIEW_CAM", camd); pcol.objects.link(cam)
cam.location = (44, -70, 26)
look = (Vector((2, 0, 7)) - cam.location).to_track_quat("-Z", "Y")
cam.rotation_euler = look.to_euler()
scene.camera = cam
w = bpy.data.worlds.new("W"); w.use_nodes = True
bgn = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bgn.inputs["Color"].default_value = (0.35, 0.55, 0.75, 1); bgn.inputs["Strength"].default_value = 1.1
scene.world = w

# ------------------------------------------------------------------ report + save + export
objs = [o for o in col.objects]
tris = sum(len(o.data.polygons) for o in objs if o.type == "MESH")
print(f"HEXA_VOYAGER objects={len(objs)} meshes={sum(1 for o in objs if o.type=='MESH')} polys={tris}")

blend_path = ROOT / "production/blender/hexa-voyager.blend"
glb_path = ROOT / "public/models/vessels/hexa-voyager.glb"
glb_path.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
bpy.ops.object.select_all(action="DESELECT")
for o in col.objects:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", use_selection=True, export_yup=True,
                          export_apply=True, export_extras=True, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("EXPORTED", glb_path, glb_path.stat().st_size)

# preview render
try:
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
        try:
            scene.render.engine = eng; break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.render.filepath = str(ROOT / "production/blender/hexa-voyager-preview.png")
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print("PREVIEW engine", scene.render.engine)
except Exception as ex:
    print("preview failed:", ex)
