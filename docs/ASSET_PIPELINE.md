# Asset pipeline
1. Edit layout in `generate_ga.py` → run it (validates rooms inside hull; writes GA JSON, SVG, web metadata + hotspots).
2. Run `build-voyager.py` in Blender (headless or via Blender MCP) → .blend + GLB (+ preview PNG).
3. Convert preview to WebP; commit to `public/models/vessels/`.
Targets: GLB < 10 MB per vessel (current 0.68 MB). Draco/meshopt not yet enabled.
