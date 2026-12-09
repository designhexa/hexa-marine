# PROGRESS

## Phase 0 — Foundation  ✅ (2026-12-07)
- Environment: Node 24.19, npm 11.17, Python 3.14, Blender 5.3 (+4.0) installed.
- **Blender MCP: NOT connected** (`localhost:9876` refused — addon server not started in the open Blender). The model was therefore built by running `build-voyager.py` **headless** with `blender.exe -b -P`, not through MCP. The same script can be pasted into a live Blender once the MCP server is connected.
- Project scaffold (Vite + React 19 + TS + Tailwind 4 + R3F/drei + GSAP/Motion/Zustand/Router/Lucide) in `hexa-marine/`; `npm install` and `npm run build` pass.
- Dummy data: `src/data/company.json`, `src/data/vessels.json` (8 vessels, only Voyager has a model).
- Docs: PRD, ARCHITECTURE, DESIGN_SYSTEM, MODELING_STANDARD, ASSET_PIPELINE, DATA_SCHEMA, DEVELOPMENT_PLAN, README (brief).

## Phase 1 — Vessel proof of concept  🟡 awaiting approval
Done:
- `production/scripts/generate_ga.py` → single source of truth `production/references/hexa-voyager-ga.json` (hull stations, 4 decks, 23 rooms, 20 equipment, nav lights, 10 hotspots, camera targets); generator validates rooms fit inside the hull.
- GA SVG `public/drawings/hexa-voyager-ga.svg`: side elevation, top view, tank top / main / accommodation / bridge deck plans, cross section @ X=8 m, dimension lines, frame refs (FR 0–100), centreline, waterline. Room elements carry `id`/`data-room` identical to the GLB object names. Visually checked in browser.
- `production/blender/build-voyager.py` → `hexa-voyager.blend`, `public/models/vessels/hexa-voyager.glb` (0.71 MB, 23 room meshes, 20 equipment, full required hierarchy), preview PNG/WebP.
- `VesselViewer` (src/engine/vessel): orbit/zoom/pan, auto-rotate, reset, fullscreen, perspective/ortho, port/stbd/bow/stern/top, day/night, wireframe, smooth camera transitions, loading progress, error + no-WebGL fallback to preview image.
- Pages: `/vessel-viewer` (loads GLB, runs hierarchy check: 10/10 nodes, 23 RM_* rooms), `/general-arrangement` (static SVG), `/` placeholder.

Verified: `npm run build` OK; dev server loads the GLB with no console errors; isometric and PORT view rendered; GA SVG is valid XML and renders.
**Not verified** (browser pane stalled on the click): wireframe, night, ortho, fullscreen, stern/bow/top presets, mobile layout.

Known limitations (blockout quality, not final):
- Hull has no real sheer or stem rake in plan (flat deck line; only the bulwark rises toward bow and stern).
- Interiors are cut-away rooms (floor, low walls, simple furniture), not detailed fit-out; equipment is primitive-based.
- No textures, no Draco/meshopt, no LOD; scene sea is a static plane (no animation).
- Viewer chunk is ~1.09 MB (lazy-loaded route).

Bottom view (2026-12-07): sea plane is now translucent, orbit may pass below the waterline, a BTM preset and an underside fill light show the red antifouling bottom. Verified in browser.


Softer shapes + exploded decks (2026-12-07), built with headless Blender again (Blender MCP connected afterwards but not used for this build):
- Hull: 44 stations (was 26), fuller rounded bow plan, analytic per-vertex normals (replaces the face-averaged normals that caused the light streaks), open top (main-deck plates close it), rubber fender strake, bulwark rising toward bow/stern.
- Superstructure: rounded-corner shells with analytic normals, forward-leaning wheelhouse front with tilted windows, rounded floors/roof/railings, raked funnel.
- Rooms are now cut-away "dolls-house" volumes (floor + low walls + furniture); corners chamfered where the house is rounded; tanks show a liquid block.
- Equipment is parented to its deck, so every DECK_xx node is a self-contained layer (EQUIPMENT/PROPULSION empties removed; viewer page check updated).
- Viewer: deck explorer panel (ALL / D03..D00), EXPLODE slider + toggle (layers lift 8 m apart, hull and shells turn into x-ray), deck isolation with a plan-style camera, room labels, hover/click room and equipment details (name, deck, type, function, size, area). Verified in browser: explode, D00/D01/D02 isolation, labels, room click panel.
- Not verified: mobile/touch layout, fullscreen, D03 isolation, equipment click.

Fleet vessel "Express 2" (2026-12-07), fast crew boat, built with headless Blender from the supplied GA drawing and four photos:
- `production/scripts/generate_express2.py` -> `express-2-ga.json` + metadata; `production/blender/build-express2.py` -> `express-2.blend`, GLB (1.4 MB), preview.
- LOA 20.83 / B 4.8 / T 1.07 m from the drawing; depth, heights, hull sections and room limits are visual estimates. Not an engineering document.
- Decks: D00 lower (13 rooms), D01 main/working deck, D02 wheelhouse (interior from the bridge photo). The supplied drawing is shown as its GA (`public/drawings/express-2-ga.webp`); photos are not stored in the repo.
- App: `/fleet` page, vessel switcher, `/vessel-viewer/:id` and `/general-arrangement/:id`; deck layout per vessel now lives in `src/data/vessels.json`.
- Room names are shown only on an isolated deck (they overlapped in the all-decks exploded view).
- Verified in browser: Express 2 load, explode, D00/D02 isolation, fleet page, GA page, Voyager explode; build passes. Not verified: mobile/touch, fullscreen, night mode and room click on Express 2.

Express 2 body revision (2026-12-07): forward bulwark split in two with the main walkway to a recessed centre door (open hatch hood above); lower, sleeker wheelhouse with rounded roof; console split around the doorway with steps up; rounded U rails on the foredeck; single wrapped bow fender; bow paint line moved forward; lower-deck rooms now follow the hull V (they previously poked through the bottom). Shapes are matched to the photos by eye. Checked with Blender renders and in the viewer; build passes.

Express 2 bulwark (2026-12-07): the bow bulwarks are now thin plates (6 cm, with a cap rail) along the deck edges instead of solid wedges; the open foredeck between them leads to the centre door, and the wheelhouse front is closed down to that deck.

Express 2 nose and water (2026-12-07): bulwark nose is raked and leans in, giving it thickness at the bow that thins to 6 cm aft. The drawn waterline is now 1.68 m (just under the side tyres; `waterline` in vessels.json) with the boot-top moved up to match; the GA draught 1.07 m is unchanged in the data. Viewer sea is now a visible rippled surface that fades for exploded/isolated decks and under-keel views (applies to both vessels).

Express 2 passenger room (2026-12-08): per the side view, the passenger floor is raised to 2.15 m on top of the fuel tank (1.15 m above the lower deck, 0.55 m below the main deck); main deck is open over it, stairs added from the lower deck and a step up to the aft door; fuel tank enlarged to fill the space beneath. The viewer sea is now fully hidden while a single deck is isolated. Checked with a section render and in the viewer (D00).

- Express 2: Passenger Seating and Passenger Bench (with their fit-out) now belong to the DECK_01_MAIN layer, so they lift with the main deck when exploded; the floor height stays sunken (z 2.15). Fuel tank and lower stairs stay in D00.

- Home: new landing page. Hero is an interactive Express 2 (src/engine/vessel/HeroVessel.tsx): mouse drag / touch swipe turns the boat with inertia, hover tilts the view, idle drift, swell rocking; vertical swipe still scrolls on touch; static preview image fallback without WebGL. Below the hero: company stats and divisions (demonstration data).

- Home reworked into 3 scroll sections over a fixed sea-less Express 2 stage: hero = solid boat, company profile = wireframe, contact = see-through hull with lifted decks (interior). Boat sits beside the copy on wide screens and above it on phones. Contact details are demonstration data.

- General Arrangement now lives inside the Vessel Viewer: a MODEL 3D / GENERAL ARRANGEMENT switch at the top right of the viewer frame swaps between the 3D viewer and the GA drawing on the same page (3D state is kept). Nav entry removed; /general-arrangement/:id redirects to /vessel-viewer/:id?view=ga.

- Home restyled after the supplied mockup: dusk sky, hills and glowing waves behind the hero (fade out on scroll), boat shown from the port side by default (eases back after a drag), round sea-water base with glowing rims, new nav (Home, Fleet, Vessel Viewer, Services, About Us, Contact, EN, search; mobile menu). EN switch and search are visual placeholders only (site is English-only, nothing to search yet). Mockup typo "BRAUGHT" kept as DRAUGHT.

- Home polish: sea base fades out after the hero; smaller hero heading/copy and shorter sections on desktop; hill silhouette now runs down to the right edge; primary button reads "Explore Vessel".
