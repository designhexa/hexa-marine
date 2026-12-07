# Modeling standard
Units: metres. Blender: X bow(+)/stern(-), Y port(+)/stbd(-), Z up; origin midship/centreline/keel baseline.
glTF export (+Y up): three.js X = bow, Y = up, Z = starboard(+); i.e. `three = [x, z_b, -y_b]`.
Hierarchy: VESSEL_ROOT → HULL, DECK_00_TANK_TOP, DECK_01_MAIN, DECK_02_ACCOMMODATION, DECK_03_BRIDGE, EQUIPMENT, PROPULSION, HOTSPOTS, CAMERA_TARGETS.
Naming: rooms `RM_*`, equipment `EQ_*`, hotspots `HS_*`, camera targets `CT_*`, nav lights `NL_*` — identical to SVG ids and JSON. Custom properties exported as glTF extras. Materials PBR (Principled). Never merge the vessel into one mesh.
