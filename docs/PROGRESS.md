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
- Bow stem is raked at the keel but still blunt in plan; faint light streaks remain on the hull side (cause not isolated; triangulating the loft did not remove them).
- Interiors are simple room volumes (no furniture); equipment is primitive-based.
- No textures, no Draco/meshopt, no LOD; scene sea is a static plane (no animation).
- Viewer chunk is ~1.09 MB (lazy-loaded route).

Bottom view (2026-12-07): sea plane is now translucent, orbit may pass below the waterline, a BTM preset and an underside fill light show the red antifouling bottom. Verified in browser.
