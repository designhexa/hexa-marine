"""
Express 2 (fast crew boat) - layout data transcribed from the supplied GA drawing and photos.

LOA / LWL / breadth / draught come from the drawing's "Principal Dimensions" block. Everything else
(room limits, heights, hull sections) is read by eye from the drawing: a visualisation, not engineering data.

Positions use s = metres aft of the stem tip, y = +port / -starboard, z = metres above the lowest point.
Outputs production/references/express-2-ga.json and public/models/vessels/express-2-metadata.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOA, LWL, B, T = 20.83, 18.77, 4.8, 1.07
DEPTH = 2.35   # estimated from the profile (keel to main deck midship)
DECKS = {"DECK_00_LOWER": 1.0, "DECK_01_MAIN": 2.7, "DECK_02_WHEELHOUSE": 3.8}
NOTE = ("Principal dimensions from the supplied GA drawing; layout and heights estimated visually from the drawing "
        "and photos. 3D visualisation only - not an engineering document.")

def room(i, name, deck, s0, s1, y0, y1, func, cat, z0=None):
    return {"id": i, "name": name, "deck": deck, "s": [s0, s1], "x": [round(LOA / 2 - s1, 3), round(LOA / 2 - s0, 3)],
            "y": [y0, y1], "z0": DECKS[deck] if z0 is None else z0, "height": 1.7, "function": func, "category": cat}

L, M, W = "DECK_00_LOWER", "DECK_01_MAIN", "DECK_02_WHEELHOUSE"   # the sunken passenger room belongs to the main deck layer
PAX_Z = 2.15   # raised passenger floor on top of the fuel tank, about half a step below the main deck (side view)
rooms = [
    room("RM_FOREPEAK", "Forepeak Store", L, 3.2, 4.95, -1.05, 1.05, "Anchor rope and deck stores", "storage"),
    room("RM_BERTH_SB", "Crew Bunk (Stbd)", L, 5.0, 6.8, -1.95, -0.5, "Crew sleeping berth", "accommodation"),
    room("RM_BERTH_PS", "Crew Bunk (Port)", L, 5.0, 6.8, 0.5, 1.95, "Crew sleeping berth", "accommodation"),
    room("RM_BUNK_LOBBY", "Bunk Lobby", L, 5.0, 7.8, -0.48, 0.48, "Access to berths, shower and WC", "circulation"),
    room("RM_SHOWER", "Shower", L, 6.85, 7.8, -2.05, -0.5, "Crew shower", "service"),
    room("RM_WC", "WC", L, 6.85, 7.8, 0.5, 2.05, "Crew toilet", "service"),
    room("RM_GALLEY", "Galley", L, 7.85, 9.9, -2.05, -0.35, "Sink and stove", "service"),
    room("RM_MESS", "Mess", L, 7.85, 9.9, 0.35, 2.05, "Crew dining", "accommodation"),
    room("RM_PASSENGER", "Passenger Seating", M, 9.95, 11.9, -1.85, -0.3, "Crew transfer passenger seats", "accommodation", PAX_Z),
    room("RM_LOUNGE", "Passenger Bench", M, 9.95, 11.9, 0.3, 1.85, "L-shaped passenger bench", "accommodation", PAX_Z),
    room("RM_ENGINE_ROOM", "Engine Room", L, 11.9, 15.9, -2.1, 2.1, "Twin propulsion engines", "machinery"),
    room("RM_AFT_COMPARTMENT", "Aft Compartment", L, 15.95, 18.9, -2.1, 2.1, "Fresh water tanks and shaft space", "storage"),
    room("RM_STEERING", "Steering Gear", L, 18.95, 20.55, -2.05, 2.05, "Rudder stocks and steering gear", "machinery"),
    room("RM_WHEELHOUSE", "Wheelhouse", W, 7.05, 9.85, -1.6, 1.6, "Navigation and manoeuvring", "navigation"),
]
ga = {"meta": {"vessel": "Express 2", "type": "Fast Crew Boat", "callSign": "YDA 4678", "units": "m", "disclaimer": NOTE},
      "dimensions": {"loa": LOA, "lwl": LWL, "breadth": B, "depth": DEPTH, "draft": T},
      "deckElevations": DECKS, "rooms": rooms}
(ROOT / "production/references/express-2-ga.json").write_text(json.dumps(ga, indent=1), encoding="utf-8")

meta = {"meta": {**ga["meta"], "yearBuilt": None},
        "coordinateSystem": "Blender X bow+, Y port+, Z up; origin midship, centreline, lowest point",
        "dimensions": ga["dimensions"], "deckElevations": DECKS,
        "rooms": [{k: v for k, v in r.items() if k != "s"} for r in rooms], "equipment": [],
        "model": {"glb": "/models/vessels/express-2.glb", "preview": "/models/vessels/express-2-preview.webp",
                  "rootName": "VESSEL_ROOT", "hierarchy": ["VESSEL_ROOT", "HULL", *DECKS]}}
(ROOT / "public/models/vessels/express-2-metadata.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
print("OK rooms", len(rooms))
