# Architecture
- `src/engine/core`: PerformanceManager (`performance.ts`), AssetLoader (`useJson`), future SceneManager.
- `src/engine/vessel`: VesselViewer (+ CameraController); planned DeckExplorer, ExplodedViewController, XRayController, SectionViewController, HotspotManager, GAViewer.
- `src/engine/shipyard`, `docking`, `interactions`: later phases.
- Data-driven: vessel config in `src/data/vessels.json`; per-vessel metadata/hotspots JSON next to the GLB.
- Single source of truth: `production/references/hexa-voyager-ga.json` → SVG (generate_ga.py), GLB (build-voyager.py), web metadata/hotspots.
- Routes are lazy-loaded; GLBs load per page; GLTF cache cleared on unmount.
