#!/usr/bin/env python
"""
HEXA Voyager - dummy General Arrangement generator.

Single source of truth for the vessel layout.  Produces:
  production/references/hexa-voyager-ga.json     (structured coordinates)
  public/drawings/hexa-voyager-ga.svg            (technical drawing)
  public/models/vessels/hexa-voyager-metadata.json
  public/models/vessels/hexa-voyager-hotspots.json

Blender (build-voyager.py) reads the same JSON, so SVG, JSON and GLB share IDs
and dimensions.  DEMONSTRATION DATA ONLY - not a valid engineering document.

Coordinates (metres, Blender convention):  X bow(+)/stern(-), Y port(+)/stbd(-), Z up.
Origin: X = midship (LOA/2), Y = centreline, Z = baseline (keel).
"""
import json, math, os, sys, html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOA, B, D, T = 65.0, 16.0, 6.5, 5.0
HALF = LOA / 2
FRAME_SP = 0.65  # 100 frames over LOA
TANK_TOP = 1.4
DECK_Z = {"DECK_00_TANK_TOP": TANK_TOP, "DECK_01_MAIN": D,
          "DECK_02_ACCOMMODATION": 9.5, "DECK_03_BRIDGE": 12.5}
WHEELHOUSE_TOP = 15.3

# ------------------------------------------------------------------ hull
def hb(u):
    """half breadth at main deck, u = 0 (stern) .. 1 (bow)"""
    h = B / 2
    if u < 0.15:
        return h * (0.80 + 0.20 * math.sin(u / 0.15 * math.pi / 2))
    if u <= 0.64:
        return h
    t = (u - 0.64) / 0.36
    return max(0.12, h * (1 - t ** 2.1) ** 0.62)

def keel_z(u):
    z = 0.0
    if u < 0.12:
        z = 1.3 * ((0.12 - u) / 0.12) ** 2
    if u > 0.62:
        z = max(z, 4.6 * ((u - 0.62) / 0.38) ** 4)
    return z

def ring(u):
    h, zk = hb(u), keel_z(u)
    rb = min(1.8, (D - zk) * 0.5)
    t = max(0.0, (u - 0.5) / 0.5)
    fl = 0.32 * t ** 1.3          # bow flare: sides lean outward going up
    w = lambda z: h * (1 - fl * (D - z) / D)
    ztop = zk + rb
    hs = w(ztop)
    kb = 0.55 * hs
    pts = []
    for k in range(5):  # bilge arc
        th = k * math.pi / 8
        pts.append((kb + (hs - kb) * math.sin(th), zk + rb * (1 - math.cos(th))))
    zb = min(max(ztop + 0.35, T + 0.2), D - 0.3)
    za = (ztop + zb) / 2
    for z in (za, zb, D):
        pts.append((w(z), z))
    pts.insert(0, (0.0, zk))
    return [[round(y, 3), round(z, 3)] for y, z in pts]

def half_width_at(x, z):
    """hull half width at (x, z) using the same ring as exported."""
    r = ring(min(1, max(0, (x + HALF) / LOA)))
    if z <= r[0][1]:
        return 0.0
    for (y0, z0), (y1, z1) in zip(r, r[1:]):
        if z0 <= z <= z1 and z1 > z0:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
    return r[-1][0]

N_ST = 44
stations = []
for i in range(N_ST):
    u = i / (N_ST - 1)
    stations.append({"index": i, "x": round(-HALF + u * LOA, 3), "ring": ring(u)})

# ------------------------------------------------------------------ rooms
def room(id, name, deck, x0, x1, y0, y1, func, cat="accommodation", h=None):
    z0 = DECK_Z[deck]
    return {"id": id, "name": name, "deck": deck, "category": cat,
            "x": [x0, x1], "y": [y0, y1], "z0": z0,
            "height": h or (DECK_Z.get(NEXT[deck], z0 + 3) - z0),
            "centre": [round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3), round(z0 + 1.2, 3)],
            "size": [round(x1 - x0, 3), round(y1 - y0, 3)], "function": func}

NEXT = {"DECK_00_TANK_TOP": "DECK_01_MAIN", "DECK_01_MAIN": "DECK_02_ACCOMMODATION",
        "DECK_02_ACCOMMODATION": "DECK_03_BRIDGE", "DECK_03_BRIDGE": None}
DECK_H = {"DECK_03_BRIDGE": 2.8}

rooms = [
    # Tank top / below main deck
    room("RM_ENGINE_ROOM", "Engine Room", "DECK_00_TANK_TOP", -8, 12, -6.6, 6.6, "Main engines, gensets and auxiliary machinery", "machinery"),
    room("RM_STEERING_GEAR", "Steering Gear Room", "DECK_00_TANK_TOP", -29, -22, -4.0, 4.0, "Rudder steering gear", "machinery"),
    room("RM_FW_TANK", "Fresh Water Tank", "DECK_00_TANK_TOP", -22, -8, -5.5, 5.5, "Fresh water storage", "tank"),
    room("RM_FO_TANK_PS", "Fuel Oil Tank (Port)", "DECK_00_TANK_TOP", 12, 20, 0.2, 5.4, "Marine gas oil storage", "tank"),
    room("RM_FO_TANK_SB", "Fuel Oil Tank (Stbd)", "DECK_00_TANK_TOP", 12, 20, -5.4, -0.2, "Marine gas oil storage", "tank"),
    room("RM_BOW_THRUSTER", "Bow Thruster Room", "DECK_00_TANK_TOP", 20, 23.0, -3.8, 3.8, "Tunnel thruster machinery", "machinery"),
    room("RM_CHAIN_LOCKER", "Chain Locker", "DECK_00_TANK_TOP", 23.2, 25.6, -1.6, 1.6, "Anchor chain stowage", "storage"),
    # Main deck house
    room("RM_GALLEY", "Galley", "DECK_01_MAIN", 4, 11, -5.6, -0.9, "Food preparation"),
    room("RM_MESS", "Mess Room", "DECK_01_MAIN", 11, 20, -5.6, -0.9, "Crew dining and recreation"),
    room("RM_STORE", "Provision Store", "DECK_01_MAIN", 4, 9, 0.9, 5.6, "Dry and cold provisions", "storage"),
    room("RM_LAUNDRY", "Laundry", "DECK_01_MAIN", 9, 13, 0.9, 5.6, "Laundry and drying room", "service"),
    room("RM_CREW_CABIN_01", "Crew Cabin 01", "DECK_01_MAIN", 13, 16.5, 0.9, 5.6, "Two-person crew cabin"),
    room("RM_CREW_CABIN_02", "Crew Cabin 02", "DECK_01_MAIN", 16.5, 20, 0.9, 5.6, "Two-person crew cabin"),
    room("RM_CORRIDOR_D01", "Main Deck Corridor", "DECK_01_MAIN", 4, 20, -0.9, 0.9, "Internal passage and stair access", "circulation"),
    # Accommodation deck
    room("RM_CREW_CABIN_03", "Crew Cabin 03", "DECK_02_ACCOMMODATION", 5, 9, -5.0, -0.9, "Two-person crew cabin"),
    room("RM_CREW_CABIN_04", "Crew Cabin 04", "DECK_02_ACCOMMODATION", 9, 13, -5.0, -0.9, "Two-person crew cabin"),
    room("RM_CREW_CABIN_05", "Crew Cabin 05", "DECK_02_ACCOMMODATION", 5, 9, 0.9, 5.0, "Two-person crew cabin"),
    room("RM_CREW_CABIN_06", "Crew Cabin 06", "DECK_02_ACCOMMODATION", 9, 13, 0.9, 5.0, "Two-person crew cabin"),
    room("RM_CAPTAIN_CABIN", "Master's Cabin", "DECK_02_ACCOMMODATION", 13, 19, -5.0, -0.9, "Master's cabin and day room"),
    room("RM_CHIEF_ENG_CABIN", "Chief Engineer's Cabin", "DECK_02_ACCOMMODATION", 13, 19, 0.9, 5.0, "Chief engineer's cabin"),
    room("RM_CORRIDOR_D02", "Accommodation Corridor", "DECK_02_ACCOMMODATION", 5, 19, -0.9, 0.9, "Internal passage", "circulation"),
    # Bridge deck
    room("RM_WHEELHOUSE", "Wheelhouse", "DECK_03_BRIDGE", 11, 18, -4.8, 4.8, "Navigation and vessel control", "navigation"),
    room("RM_CHART_ROOM", "Chart & Radio Room", "DECK_03_BRIDGE", 8, 11, -4.8, 4.8, "Charts, radio and electronics", "navigation"),
]
for r in rooms:
    if r["deck"] in DECK_H:
        r["height"] = DECK_H[r["deck"]]

# ------------------------------------------------------------------ equipment
def eq(id, name, kind, pos, size, func, deck="DECK_01_MAIN", **extra):
    d = {"id": id, "name": name, "kind": kind, "deck": deck, "position": pos,
         "size": size, "function": func}
    d.update(extra)
    return d

equipment = [
    eq("EQ_TOWING_WINCH", "Towing Winch", "winch", [0.0, 0.0, D], [4.0, 5.0, 2.0], "Main towing drum, 150 t dummy rating"),
    eq("EQ_ANCHOR_WINCH_PS", "Anchor Handling Winch (Port)", "winch", [3.0, 4.2, D], [2.5, 2.2, 1.6], "Anchor handling drum"),
    eq("EQ_ANCHOR_WINCH_SB", "Anchor Handling Winch (Stbd)", "winch", [3.0, -4.2, D], [2.5, 2.2, 1.6], "Anchor handling drum"),
    eq("EQ_STERN_ROLLER", "Stern Roller", "roller", [-32.0, 0.0, D - 0.2], [1.8, 6.0, 1.8], "Anchor and wire stern roller"),
    eq("EQ_SHARK_JAWS", "Shark Jaws", "fitting", [-21.5, 0.0, D], [1.2, 2.4, 1.0], "Chain stopper / towing pins"),
    eq("EQ_TOWING_PINS", "Towing Pins", "fitting", [-12.0, 0.0, D], [0.6, 3.6, 1.2], "Retractable towing pins"),
    eq("EQ_CRANE", "Knuckle-Boom Crane", "crane", [2.0, -6.3, D], [1.6, 1.6, 1.0], "Deck crane, 5 t dummy rating", boom=9.0),
    eq("EQ_WINDLASS", "Windlass", "winch", [23.0, 0.0, D], [2.4, 3.2, 1.2], "Anchor windlass on forecastle"),
    eq("EQ_FUNNEL", "Funnel", "funnel", [6.0, 0.0, DECK_Z["DECK_03_BRIDGE"]], [2.4, 3.6, 4.2], "Engine exhaust casing", deck="DECK_03_BRIDGE"),
    eq("EQ_NAV_MAST", "Navigation Mast", "mast", [14.0, 0.0, WHEELHOUSE_TOP], [0.5, 0.5, 6.5], "Radar, antennas and masthead light", deck="DECK_03_BRIDGE"),
    eq("EQ_LIFEBOAT_PS", "Lifeboat (Port)", "lifeboat", [14.0, 6.2, DECK_Z["DECK_02_ACCOMMODATION"]], [6.0, 2.0, 2.0], "Enclosed lifeboat on davit", deck="DECK_02_ACCOMMODATION"),
    eq("EQ_LIFEBOAT_SB", "Lifeboat (Stbd)", "lifeboat", [14.0, -6.2, DECK_Z["DECK_02_ACCOMMODATION"]], [6.0, 2.0, 2.0], "Enclosed lifeboat on davit", deck="DECK_02_ACCOMMODATION"),
    eq("EQ_PROP_PS", "Propeller + Nozzle (Port)", "propeller", [-31.0, 4.6, 1.4], [3.2, 3.2, 3.2], "Controllable pitch propeller", deck="DECK_00_TANK_TOP"),
    eq("EQ_PROP_SB", "Propeller + Nozzle (Stbd)", "propeller", [-31.0, -4.6, 1.4], [3.2, 3.2, 3.2], "Controllable pitch propeller", deck="DECK_00_TANK_TOP"),
    eq("EQ_RUDDER_PS", "Rudder (Port)", "rudder", [-33.1, 4.6, 1.4], [1.6, 0.3, 3.2], "Flap rudder", deck="DECK_00_TANK_TOP"),
    eq("EQ_RUDDER_SB", "Rudder (Stbd)", "rudder", [-33.1, -4.6, 1.4], [1.6, 0.3, 3.2], "Flap rudder", deck="DECK_00_TANK_TOP"),
    eq("EQ_MAIN_ENGINE_PS", "Main Engine (Port)", "engine", [-1.0, 3.0, TANK_TOP], [5.5, 1.8, 2.6], "Medium-speed diesel, dummy 2,400 kW", deck="DECK_00_TANK_TOP"),
    eq("EQ_MAIN_ENGINE_SB", "Main Engine (Stbd)", "engine", [-1.0, -3.0, TANK_TOP], [5.5, 1.8, 2.6], "Medium-speed diesel, dummy 2,400 kW", deck="DECK_00_TANK_TOP"),
    eq("EQ_GENSET", "Generator Set", "engine", [7.0, 0.0, TANK_TOP], [3.0, 1.4, 1.8], "Auxiliary generator", deck="DECK_00_TANK_TOP"),
    eq("EQ_BOW_THRUSTER", "Bow Thruster", "thruster", [22.0, 0.0, 2.6], [1.4, 6.0, 1.4], "Transverse tunnel thruster", deck="DECK_00_TANK_TOP"),
]
nav_lights = [
    {"id": "NL_MASTHEAD", "colour": "white", "position": [14.0, 0.0, WHEELHOUSE_TOP + 6.5]},
    {"id": "NL_PORT", "colour": "red", "position": [13.5, 7.0, DECK_Z["DECK_03_BRIDGE"] + 1.4]},
    {"id": "NL_STBD", "colour": "green", "position": [13.5, -7.0, DECK_Z["DECK_03_BRIDGE"] + 1.4]},
    {"id": "NL_STERN", "colour": "white", "position": [-31.0, 0.0, D + 1.6]},
]

# houses (superstructure blocks)
houses = [
    {"id": "HS_BLOCK_MAIN", "deck": "DECK_01_MAIN", "x": [4, 20], "halfWidth": 5.6, "z0": D, "z1": DECK_Z["DECK_02_ACCOMMODATION"]},
    {"id": "HS_BLOCK_ACC", "deck": "DECK_02_ACCOMMODATION", "x": [5, 19], "halfWidth": 5.0, "z0": DECK_Z["DECK_02_ACCOMMODATION"], "z1": DECK_Z["DECK_03_BRIDGE"]},
    {"id": "HS_BLOCK_BRIDGE", "deck": "DECK_03_BRIDGE", "x": [8, 18], "halfWidth": 4.8, "z0": DECK_Z["DECK_03_BRIDGE"], "z1": WHEELHOUSE_TOP,
     "wings": {"halfWidth": 7.2, "x": [11, 18]}},
]

# ------------------------------------------------------------------ hotspots
def cam(c, off):
    return {"position": [round(c[i] + off[i], 2) for i in range(3)], "target": [round(v, 2) for v in c]}

def room_c(rid):
    r = next(r for r in rooms if r["id"] == rid)
    return [r["centre"][0], r["centre"][1], r["z0"] + r["height"] / 2]

def eq_c(eid):
    e = next(e for e in equipment if e["id"] == eid)
    return [e["position"][0], e["position"][1], e["position"][2] + e["size"][2] / 2]

hot_def = [
    ("HS_WHEELHOUSE", "Wheelhouse", "RM_WHEELHOUSE", room_c("RM_WHEELHOUSE"), [16, -18, 8],
     "Navigation and vessel control", "Elevated bridge with 360-degree visibility over the working deck, dynamic positioning console and towing control.",
     {"Bridge height": "12.5 m above baseline", "Console": "Dummy DP-1 bridge"}),
    ("HS_ENGINE_ROOM", "Engine Room", "RM_ENGINE_ROOM", room_c("RM_ENGINE_ROOM"), [12, -20, 10],
     "Propulsion machinery space", "Twin medium-speed diesels, generator set and auxiliary systems located midship below the main deck.",
     {"Main engines": "2 x 2,400 kW (dummy)", "Genset": "1 x 400 kW (dummy)"}),
    ("HS_CREW_CABIN", "Crew Cabin", "RM_CREW_CABIN_03", room_c("RM_CREW_CABIN_03"), [-4, -12, 9],
     "Crew accommodation", "Twin-berth cabins on the accommodation deck with private washroom.",
     {"Berths": "2 per cabin", "Area": "approx. 16 m2"}),
    ("HS_MESS_ROOM", "Mess Room", "RM_MESS", room_c("RM_MESS"), [4, -14, 8],
     "Dining and recreation", "Shared dining and recreation space forward on the main deck house.",
     {"Seating": "14 persons", "Area": "approx. 38 m2"}),
    ("HS_GALLEY", "Galley", "RM_GALLEY", room_c("RM_GALLEY"), [-6, -14, 8],
     "Food preparation", "Fully equipped galley adjacent to the mess room and provision store.",
     {"Area": "approx. 29 m2"}),
    ("HS_CARGO_DECK", "Cargo Deck", "EQ_TOWING_WINCH", [-16, 0, D], [-6, -22, 18],
     "Open working deck", "Open aft working deck for deck cargo, towing and anchor handling operations.",
     {"Deck area": "approx. 330 m2", "Deck strength": "5 t/m2 (dummy)"}),
    ("HS_TOWING_WINCH", "Towing Winch", "EQ_TOWING_WINCH", eq_c("EQ_TOWING_WINCH"), [-8, -13, 7],
     "Towing and anchor handling", "Main towing drum positioned behind the house at the forward end of the working deck.",
     {"Rating": "150 t bollard pull (dummy)"}),
    ("HS_ANCHOR_HANDLING", "Anchor Handling Area", "EQ_STERN_ROLLER", [-26, 0, D], [-6, -14, 8],
     "Anchor handling", "Stern roller, shark jaws and towing pins for anchor and chain handling.",
     {"Stern roller": "6.0 m wide"}),
    ("HS_NAV_MAST", "Navigation Mast", "EQ_NAV_MAST", eq_c("EQ_NAV_MAST"), [10, -14, 4],
     "Sensors and antennas", "Radar, GNSS and communication antennas with masthead navigation light.",
     {"Height": "approx. 22 m above baseline"}),
    ("HS_PROPULSION", "Propulsion System", "EQ_PROP_PS", [-31.5, 0, 1.4], [-9, -9, 5],
     "Thrust and steering", "Twin nozzle-mounted controllable pitch propellers with flap rudders.",
     {"Propellers": "2 x 3.2 m CPP (dummy)"}),
]
hotspots = []
for hid, name, target, c, off, func, desc, specs in hot_def:
    hotspots.append({"id": hid, "name": name, "target": target, "position": [round(v, 3) for v in c],
                     "camera": cam(c, off), "function": func, "description": desc,
                     "specs": specs, "image": None})

# camera targets per deck
camera_targets = {}
for d, z in DECK_Z.items():
    camera_targets[d] = {"position": [-8, -26, z + 14], "target": [0, 0, z + 1]}

# ------------------------------------------------------------------ validation
def validate():
    errs = []
    for r in rooms:
        x0, x1 = r["x"]; y0, y1 = r["y"]
        zs = [r["z0"] + 0.05, r["z0"] + r["height"] - 0.05] if r["deck"] == "DECK_00_TANK_TOP" else [r["z0"]]
        for x in (x0, x1):
            for z in zs:
                w = half_width_at(x, z) if r["deck"] == "DECK_00_TANK_TOP" else hb((x + HALF) / LOA)
                if max(abs(y0), abs(y1)) > w - 0.05:
                    errs.append(f"{r['id']} outside hull at x={x} z={z} (w={w:.2f})")
        if r["deck"] == "DECK_00_TANK_TOP":
            for x in (x0, x1):
                if keel_z((x + HALF) / LOA) > TANK_TOP:
                    errs.append(f"{r['id']} keel above tank top at x={x}")
    ids = [r["id"] for r in rooms] + [e["id"] for e in equipment]
    if len(ids) != len(set(ids)):
        errs.append("duplicate ids")
    if errs:
        print("GA VALIDATION FAILED:\n  " + "\n  ".join(errs)); sys.exit(1)

validate()

ga = {
    "meta": {"vessel": "HEXA Voyager", "type": "Anchor Handling Tug Supply", "yearBuilt": 2018,
             "disclaimer": "DEMONSTRATION DATA - dummy General Arrangement for website visualisation only. Not a valid engineering document.",
             "units": "m", "frameSpacing": FRAME_SP, "frames": round(LOA / FRAME_SP)},
    "coordinateSystem": {
        "blender": "X bow(+)/stern(-), Y port(+)/starboard(-), Z up; origin at midship, centreline, baseline",
        "gltfExport": "Blender Z-up -> glTF Y-up: (x, y, z)_blender = (x, -z, y)_gltf; i.e. Three.js X = bow, Y = up, Z = starboard (+)",
        "threejs": "X bow(+), Y up, Z starboard(+). Position[b] -> three = [x, z, -y]"},
    "dimensions": {"loa": LOA, "breadth": B, "depth": D, "draft": T, "waterlineZ": T,
                   "wheelhouseTop": WHEELHOUSE_TOP, "mastTop": WHEELHOUSE_TOP + 6.5, "bulwarkHeight": 1.2},
    "deckElevations": DECK_Z,
    "hull": {"stations": stations, "ringNote": "half ring (starboard side, +y listed as magnitude) from keel centre to sheer; mirror for port"},
    "houses": houses,
    "rooms": rooms,
    "equipment": equipment,
    "navigationLights": nav_lights,
    "hotspots": [h["id"] for h in hotspots],
    "cameraTargets": camera_targets,
}
(ROOT / "production" / "references").mkdir(parents=True, exist_ok=True)
(ROOT / "production/references/hexa-voyager-ga.json").write_text(json.dumps(ga, indent=1))

# ------------------------------------------------------------------ SVG
S = 15.0       # px per metre
MX = 90        # left margin
W_SHEET, H_SHEET = 1800, 2420
out = []
def add(s): out.append(s)

def fx(x): return MX + (x + HALF) * S

def line(x1, y1, x2, y2, cls="ln", extra=""):
    add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="{cls}" {extra}/>')

def text(x, y, s, cls="t", anchor="middle", extra=""):
    add(f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}" {extra}>{html.escape(s, quote=False)}</text>')

def dim_h(x0, x1, y, label, off=0):
    line(x0, y, x1, y, "dim")
    for xx in (x0, x1):
        line(xx, y - 6, xx, y + 6, "dim")
    text((x0 + x1) / 2, y - 5, label, "td")

def dim_v(x, y0, y1, label):
    line(x, y0, x, y1, "dim")
    for yy in (y0, y1):
        line(x - 6, yy, x + 6, yy, "dim")
    add(f'<text x="{x-6:.1f}" y="{(y0+y1)/2:.1f}" class="td" text-anchor="middle" transform="rotate(-90 {x-6:.1f} {(y0+y1)/2:.1f})">{label}</text>')

def title(y, s):
    text(MX, y, s, "tv", "start")

def frame_marks(y_top, y_bot, label_y):
    nfr = round(LOA / FRAME_SP)
    for f in range(0, nfr + 1, 10):
        x = fx(-HALF + f * FRAME_SP)
        line(x, y_top, x, y_bot, "frame")
        text(x, label_y, f"FR {f}", "tf")

add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W_SHEET} {H_SHEET}" width="{W_SHEET}" height="{H_SHEET}" id="hexa-voyager-ga" font-family="Space Grotesk, Inter, sans-serif">')
add('''<defs><style>
.bg{fill:#081B2B}.ln{stroke:#E7EDF2;stroke-width:1.2;fill:none}.hull{stroke:#FFFFFF;stroke-width:2;fill:rgba(57,185,215,.05)}
.cl{stroke:#39B9D7;stroke-width:1;stroke-dasharray:14 4 2 4;fill:none}.wl{stroke:#39B9D7;stroke-width:1.2;stroke-dasharray:8 4;fill:none}
.frame{stroke:#12354D;stroke-width:.8;fill:none}.dim{stroke:#39B9D7;stroke-width:.9;fill:none}
.room{fill:rgba(57,185,215,.07);stroke:#8FB4C7;stroke-width:1}.room:hover,.room.active{fill:rgba(57,185,215,.4);stroke:#39B9D7;stroke-width:2}
.room-side{fill:rgba(57,185,215,.05);stroke:#5E8196;stroke-width:.7}.room-side.active{fill:rgba(57,185,215,.4);stroke:#39B9D7}
.eq{fill:rgba(231,237,242,.12);stroke:#E7EDF2;stroke-width:1}
.t{fill:#E7EDF2;font-size:9px;font-family:"JetBrains Mono",Consolas,monospace}.tf{fill:#5E8196;font-size:9px;font-family:"JetBrains Mono",Consolas,monospace}
.td{fill:#39B9D7;font-size:11px;font-family:"JetBrains Mono",Consolas,monospace}.tv{fill:#FFFFFF;font-size:15px;font-weight:600;letter-spacing:.08em}
.tt{fill:#FFFFFF;font-size:26px;font-weight:700}.ts{fill:#8FB4C7;font-size:11px;font-family:"JetBrains Mono",Consolas,monospace}
</style></defs>''')
add(f'<rect class="bg" width="{W_SHEET}" height="{H_SHEET}"/>')
add(f'<rect x="20" y="20" width="{W_SHEET-40}" height="{H_SHEET-40}" fill="none" stroke="#E7EDF2" stroke-width="1.5"/>')
text(MX, 70, "HEXA VOYAGER — GENERAL ARRANGEMENT", "tt", "start")
text(MX, 92, "ANCHOR HANDLING TUG SUPPLY · LOA 65.0 m · B 16.0 m · D 6.5 m · T 5.0 m · DEMONSTRATION DATA — NOT AN ENGINEERING DOCUMENT", "ts", "start")

def hull_outline_plan(cy):
    pts_s = []
    for i in range(0, 101):
        u = i / 100
        pts_s.append((fx(-HALF + u * LOA), cy - hb(u) * S))
    pts_p = [(x, cy + (cy - y)) for x, y in reversed(pts_s)]
    pts = pts_s + pts_p
    add('<polygon class="hull" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '"/>')

def plan_view(y0, label, deck):
    cy = y0 + 150
    title(y0 + 8, label)
    frame_marks(y0 + 20, y0 + 280, y0 + 292)
    hull_outline_plan(cy)
    line(MX - 20, cy, fx(HALF) + 20, cy, "cl")
    for r in rooms:
        if r["deck"] != deck: continue
        x0, x1 = r["x"]; ya, yb = r["y"]
        add(f'<g id="{r["id"]}" class="room" data-room="{r["id"]}" data-deck="{deck}">'
            f'<rect x="{fx(x0):.1f}" y="{cy - yb*S:.1f}" width="{(x1-x0)*S:.1f}" height="{(yb-ya)*S:.1f}"/>')
        short = r["name"].replace(" Cabin", " CAB").upper()
        text(fx((x0 + x1) / 2), cy - ((ya + yb) / 2) * S + 3, short if (x1 - x0) * S > len(short) * 5.2 else r["id"].split("_")[-1], "t")
        add('</g>')
    for e in equipment:
        if e["deck"] != deck and not (deck == "DECK_01_MAIN" and e["kind"] in ("winch", "roller", "fitting", "crane")): continue
        if e["deck"] != deck: continue
        px, py = e["position"][0], e["position"][1]
        w, d = e["size"][0], e["size"][1]
        add(f'<rect class="eq" data-equipment="{e["id"]}" x="{fx(px - w/2):.1f}" y="{cy - (py + d/2)*S:.1f}" width="{w*S:.1f}" height="{d*S:.1f}"/>')
    dim_h(fx(-HALF), fx(HALF), y0 + 312, f"{LOA:.1f} m")
    return cy

def main_deck_plan(y0, label):
    cy = plan_view(y0, label, "DECK_01_MAIN")
    for e in equipment:
        if e["kind"] in ("winch", "roller", "fitting", "crane") and e["deck"] == "DECK_01_MAIN":
            px, py = e["position"][0], e["position"][1]
            w, d = e["size"][0], e["size"][1]
            add(f'<g data-equipment="{e["id"]}"><rect class="eq" x="{fx(px - w/2):.1f}" y="{cy - (py + d/2)*S:.1f}" width="{w*S:.1f}" height="{d*S:.1f}"/></g>')
            text(fx(px), cy - py * S + 3, e["id"].replace("EQ_", "")[:10], "t")
    text(fx(-17), cy + 4, "CARGO DECK (OPEN)", "ts")

# --- side elevation
y_side = 130
base_y = y_side + 360
def fz(z): return base_y - z * S
title(y_side, "SIDE ELEVATION (PORT)")
frame_marks(y_side + 14, base_y + 8, base_y + 22)
top_pts = [(fx(-HALF + i / 100 * LOA), fz(D)) for i in range(0, 101)]
keel_pts = [(fx(-HALF + i / 100 * LOA), fz(keel_z(i / 100))) for i in range(100, -1, -1)]
add('<polygon class="hull" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in top_pts + keel_pts) + '"/>')
# bulwark
line(fx(-HALF), fz(D + 1.2), fx(HALF - 8), fz(D + 1.2), "ln")
line(fx(-HALF), fz(D), fx(-HALF), fz(D + 1.2), "ln")
line(fx(HALF - 8), fz(D + 1.2), fx(HALF - 1.5), fz(D + 1.2), "ln")
line(fx(HALF - 1.5), fz(D + 1.2), fx(HALF - 0.4), fz(D), "ln")
line(fx(-HALF - 5), fz(T), fx(HALF + 5), fz(T), "wl")
text(fx(HALF) + 8, fz(T) - 4, "WL T=5.0", "td", "start")
line(fx(-HALF) - 20, fz(0), fx(HALF) + 20, fz(0), "cl")
text(fx(-HALF) - 24, fz(0) + 4, "BL", "tf", "end")
# decks lines and houses
for h in houses:
    x0, x1 = h["x"]
    add(f'<rect class="eq" x="{fx(x0):.1f}" y="{fz(h["z1"]):.1f}" width="{(x1-x0)*S:.1f}" height="{(h["z1"]-h["z0"])*S:.1f}"/>')
# windows
for zz in (7.7, 10.7):
    for xx in range(6, 19, 2):
        add(f'<rect x="{fx(xx):.1f}" y="{fz(zz+0.7):.1f}" width="{0.9*S:.1f}" height="{0.7*S:.1f}" fill="#12354D" stroke="#39B9D7" stroke-width=".6"/>')
add(f'<rect x="{fx(11.2):.1f}" y="{fz(14.4):.1f}" width="{6.6*S:.1f}" height="{1.0*S:.1f}" fill="#12354D" stroke="#39B9D7" stroke-width=".8"/>')
# funnel + mast + crane + etc
fu = next(e for e in equipment if e["id"] == "EQ_FUNNEL")
add(f'<rect class="eq" data-equipment="EQ_FUNNEL" x="{fx(fu["position"][0]-1.2):.1f}" y="{fz(fu["position"][2]+fu["size"][2]):.1f}" width="{2.4*S:.1f}" height="{fu["size"][2]*S:.1f}"/>')
line(fx(14), fz(WHEELHOUSE_TOP), fx(14), fz(WHEELHOUSE_TOP + 6.5), "ln", 'data-equipment="EQ_NAV_MAST"')
cr = next(e for e in equipment if e["id"] == "EQ_CRANE")
line(fx(2), fz(D), fx(2), fz(D + 3.2), "ln", 'data-equipment="EQ_CRANE" stroke-width="3"')
line(fx(2), fz(D + 3.2), fx(-6.5), fz(D + 5.5), "ln", 'data-equipment="EQ_CRANE" stroke-width="2"')
add(f'<rect class="eq" data-equipment="EQ_TOWING_WINCH" x="{fx(-2):.1f}" y="{fz(D+2):.1f}" width="{4*S:.1f}" height="{2*S:.1f}"/>')
add(f'<rect class="eq" data-equipment="EQ_WINDLASS" x="{fx(21.8):.1f}" y="{fz(D+1.2):.1f}" width="{2.4*S:.1f}" height="{1.2*S:.1f}"/>')
for pn in ("EQ_PROP_PS",):
    p = next(e for e in equipment if e["id"] == pn)
    add(f'<ellipse class="eq" data-equipment="{pn}" cx="{fx(p["position"][0]):.1f}" cy="{fz(p["position"][2]):.1f}" rx="{0.8*S:.1f}" ry="{1.6*S:.1f}"/>')
add(f'<rect class="eq" data-equipment="EQ_RUDDER_PS" x="{fx(-33.0):.1f}" y="{fz(3.0):.1f}" width="{0.4*S:.1f}" height="{3.2*S:.1f}"/>')
lb = next(e for e in equipment if e["id"] == "EQ_LIFEBOAT_PS")
add(f'<rect class="eq" data-equipment="EQ_LIFEBOAT_PS" x="{fx(11):.1f}" y="{fz(9.5+2.0):.1f}" width="{6*S:.1f}" height="{2*S:.1f}" rx="10"/>')
# rooms in side view (band per deck)
for r in rooms:
    x0, x1 = r["x"]
    add(f'<rect class="room-side" data-room="{r["id"]}" x="{fx(x0):.1f}" y="{fz(r["z0"] + r["height"]):.1f}" width="{(x1-x0)*S:.1f}" height="{r["height"]*S:.1f}" opacity="{0.9 if r["deck"]=="DECK_00_TANK_TOP" else 0.0}"/>')
# deck level markers
for d, z in DECK_Z.items():
    line(fx(HALF) + 22, fz(z), fx(HALF) + 60, fz(z), "dim")
    text(fx(HALF) + 64, fz(z) + 3, f"{d.split('_',2)[2].replace('_',' ')}  +{z:.1f}", "tf", "start")
text(fx(-HALF) + 6, fz(D + 1.2) - 6, "HEXA VOYAGER", "tv", "start", 'opacity=".0"')
dim_h(fx(-HALF), fx(HALF), base_y + 48, f"LOA {LOA:.1f} m")
dim_v(MX - 38, fz(D), fz(0), f"D {D:.1f}")
dim_v(MX - 62, fz(T), fz(0), f"T {T:.1f}")
text(fx(-HALF) + 6, base_y + 22 + 12, "AP", "tf", "start")
text(fx(HALF) - 6, base_y + 22 + 12, "FP", "tf", "end")

# --- top view
y_top = 560
cy_top = y_top + 150
title(y_top + 8, "TOP VIEW (UPPER DECKS)")
frame_marks(y_top + 20, y_top + 280, y_top + 292)
hull_outline_plan(cy_top)
line(MX - 20, cy_top, fx(HALF) + 20, cy_top, "cl")
for h in houses:
    x0, x1 = h["x"]; hw = h["halfWidth"]
    add(f'<rect class="eq" x="{fx(x0):.1f}" y="{cy_top - hw*S:.1f}" width="{(x1-x0)*S:.1f}" height="{2*hw*S:.1f}"/>')
w_ = houses[2]["wings"]
add(f'<rect class="eq" x="{fx(w_["x"][0]):.1f}" y="{cy_top - w_["halfWidth"]*S:.1f}" width="{(w_["x"][1]-w_["x"][0])*S:.1f}" height="{2*w_["halfWidth"]*S:.1f}"/>')
for e in equipment:
    if e["kind"] in ("winch", "roller", "fitting", "crane", "funnel", "lifeboat", "mast"):
        px, py = e["position"][0], e["position"][1]
        w, d = e["size"][0], e["size"][1]
        add(f'<rect class="eq" data-equipment="{e["id"]}" x="{fx(px-w/2):.1f}" y="{cy_top-(py+d/2)*S:.1f}" width="{w*S:.1f}" height="{d*S:.1f}"/>')
text(fx(-17), cy_top + 4, "CARGO DECK", "ts")
dim_v(fx(0) - 12, cy_top - 8 * S, cy_top + 8 * S, f"B {B:.1f}")

plan_view(y_top + 340, "TANK TOP PLAN  (+1.4 m)", "DECK_00_TANK_TOP")
main_deck_plan(y_top + 340 * 2, "MAIN DECK PLAN  (+6.5 m)")
plan_view(y_top + 340 * 3, "ACCOMMODATION DECK PLAN  (+9.5 m)", "DECK_02_ACCOMMODATION")
plan_view(y_top + 340 * 4, "BRIDGE DECK PLAN  (+12.5 m)", "DECK_03_BRIDGE")

# --- cross section at x=8
XS = 8.0
cx0, cy0 = 1560, 370
SS = 17.0
def sx(y): return cx0 - y * SS
def sz(z): return cy0 + 80 - z * SS * 1.0
text(cx0 - 120, y_side, "", "t")
add(f'<text x="{cx0-160:.1f}" y="{y_side}" class="tv">REPRESENTATIVE CROSS SECTION @ X={XS:.0f} m</text>')
r = ring((XS + HALF) / LOA)
pts = [(sx(-y), sz(z)) for y, z in r] + [(sx(y), sz(z)) for y, z in reversed(r)]
add('<polygon class="hull" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '"/>')
for d, z in DECK_Z.items():
    hwz = half_width_at(XS, z) if d == "DECK_00_TANK_TOP" else hb((XS + HALF) / LOA)
    if d == "DECK_00_TANK_TOP":
        line(sx(hwz), sz(z), sx(-hwz), sz(z), "ln")
for rr in rooms:
    if rr["x"][0] <= XS <= rr["x"][1]:
        ya, yb = rr["y"]
        add(f'<rect class="room-side" data-room="{rr["id"]}" x="{sx(yb):.1f}" y="{sz(rr["z0"] + rr["height"]):.1f}" width="{(yb-ya)*SS:.1f}" height="{rr["height"]*SS:.1f}" opacity=".9"/>')
        text(sx((ya + yb) / 2), sz(rr["z0"] + rr["height"] / 2), rr["name"].upper().split()[0][:8], "t")
line(sx(10), sz(0), sx(-10), sz(0), "cl")
line(sx(10), sz(T), sx(-10), sz(T), "wl")
text(sx(-9.5), sz(T) - 4, "WL", "td", "start")
line(sx(0), sz(-0.5), sx(0), sz(16), "cl")
dim_h(sx(8), sx(-8), sz(0) + 40, f"B {B:.1f} m")
text(cx0, sz(0) + 70, "PORT ◄  ► STARBOARD (VIEW LOOKING FORWARD)", "tf")

# legend
lx, ly = 1330, 650
add(f'<g transform="translate({lx},{ly})">')
text(0, 0, "NOTES", "tv", "start")
for i, s in enumerate([
    "1. All dimensions in metres. DEMONSTRATION DATA.",
    "2. Frame spacing 650 mm, FR 0 = AP, FR 100 = FP.",
    "3. +Y = port, -Y = starboard (Blender frame).",
    "4. Room / equipment IDs are shared with the GLB",
    "   and hexa-voyager-metadata.json.",
    "5. Not a valid engineering document.",
]):
    text(0, 22 + i * 15, s, "ts", "start")
add('</g>')
add('</svg>')
(ROOT / "public/drawings").mkdir(parents=True, exist_ok=True)
(ROOT / "public/drawings/hexa-voyager-ga.svg").write_text("\n".join(out), encoding="utf-8")

# ------------------------------------------------------------------ metadata & hotspots for the web
vdir = ROOT / "public/models/vessels"
vdir.mkdir(parents=True, exist_ok=True)
meta = {k: ga[k] for k in ("meta", "coordinateSystem", "dimensions", "deckElevations", "rooms", "equipment")}
meta["model"] = {"glb": "/models/vessels/hexa-voyager.glb", "preview": "/models/vessels/hexa-voyager-preview.webp",
                 "rootName": "VESSEL_ROOT", "hierarchy": ["HULL", "DECK_00_TANK_TOP", "DECK_01_MAIN", "DECK_02_ACCOMMODATION",
                                                         "DECK_03_BRIDGE", "EQUIPMENT", "PROPULSION", "HOTSPOTS", "CAMERA_TARGETS"]}
(vdir / "hexa-voyager-metadata.json").write_text(json.dumps(meta, indent=1))
(vdir / "hexa-voyager-hotspots.json").write_text(json.dumps({"hotspots": hotspots, "cameraTargets": camera_targets}, indent=1))
print("OK: rooms", len(rooms), "equipment", len(equipment), "hotspots", len(hotspots))
