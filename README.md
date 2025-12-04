# FloatingCity-HiRender

FloatingCity-HiRender is a production-ready Python pipeline that procedurally generates a floating megacity in Blender, exports modular assets as glTF, and renders them with Panda3D using real-time post processing and custom shaders.

## Features
- Procedural floating islands, building clusters, transit bridges, and force-field shields authored in Blender via `bpy`
- Automated export of LOD variants, packed texture atlases, and PBR material assignments (baseColor, metallic, roughness, normal)
- Asset pipeline utilities for HDRI generation, PBR texture synthesis, and glTF validation
- Panda3D renderer with PBS lighting, SSAO, bloom, tone mapping, volumetric fog, and water reflection shaders
- Custom GLSL for underside force-field shimmer and planar water reflections

## Repository Layout
```
blender/                         # Blender authoring scripts
docs/                            # Pipeline documentation
runtime/                         # Panda3D real-time renderer
runtime/shaders/                 # GLSL shader stages
tools/                           # Asset pipeline utilities
assets/                          # Generated assets & exports (created at runtime)
requirements.txt                 # Python dependencies
```

## Quick Start
```bash
# 1. Create a virtual environment and install dependencies
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt

# 2. Generate procedural assets inside Blender (runs headless)
blender --background --python blender/procedural_floating_city.py -- \
    --output assets/export/FloatingCity.glb \
    --texture-dir assets/textures \
    --hdri assets/hdri/sky_portal.hdr

# 3. Launch the Panda3D renderer
python runtime/main.py --scene assets/export/FloatingCity.glb
```

> The asset scripts generate textures, atlases, and HDRI maps automatically the first time you run them. You can customize parameters through CLI flags or pipeline configuration files in `config/`.

## Pipeline Overview
- **Procedural Rules**: Weighted district assignment (residential, cargo, research, aeroponics) with modular building grammar, sky-lanes, and support pylons. Terrain noise seeds and biome settings drive vegetation and lava vent placement.
- **LOD Strategy**: Each asset exports three detail levels with simplified mesh decimation and baked normal maps. `tools/generate_lods.py` can batch rebuild LODs.
- **Texture Atlasing**: `tools/build_texture_atlas.py` stitches PBR texture sets and updates glTF materials to reference atlas UVs.
- **Rendering Stack**: Panda3D’s RenderPipeline is replaced with a custom stage graph that handles deferred shading, SSAO, bloom, tone mapping, volumetric fog, and underwater caustics.

## Testing & Validation
```bash
# Validate generated glTF
python tools/validate_scene.py assets/export/FloatingCity.glb

# Run automated smoke test for the runtime renderer
pytest runtime/tests/test_loader.py

# End-to-end pipeline helper (textures -> Blender -> validation -> runtime)
python tools/run_pipeline.py full
```

## Deployment
The project can be wrapped in a web UI (e.g., Next.js) and deployed on Vercel to drive the Panda3D runtime through WebRTC streaming or recorded captures. The core Python stack described here must run on a machine with GPU support.

## License
MIT
