# FloatingCity-HiRender Pipeline

## Overview
The project is split into two major stages:

1. **Authoring** — `blender/procedural_floating_city.py` builds the modular islands, buildings, and shielding in Blender. It assigns PBR materials, instantiates sky/lighting, and exports the result to glTF (GLB) with LOD variants and custom metadata.
2. **Runtime** — `runtime/main.py` loads the scene in Panda3D, applies real-time post processing (SSAO, bloom, tone mapping), and attaches bespoke shaders for the water surface and underside force fields.

All intermediate data (textures, HDRIs, atlases, LODs) live in `assets/`.

## Asset Generation Flow
```mermaid
graph TD
    A[generate_pbr_textures.py] -->|Base PBR textures| B[Blender generator]
    B -->|FloatingCity.glb & metadata| C[validate_scene.py]
    B -->|Individual PBR maps| D[build_texture_atlas.py]
    A -->|Textures| D
    B -->|HDR requirement| E[generate_hdri.py]
    D -->|Packed atlas| F[Panda3D runtime]
    C -->|Approved assets| F
    F -->|Real-time render| G[Post-Processing Pipeline]
```

### 1. Texture Creation
Run `python tools/generate_pbr_textures.py assets/textures` to bake hero material maps (baseColor, metallic, roughness, normal). The Blender script reuses these, but they can be regenerated at any time.

### 2. Procedural City Export
Invoke Blender in headless mode:
```bash
blender --background --python blender/procedural_floating_city.py -- \
    --output assets/export/FloatingCity.glb \
    --texture-dir assets/textures \
    --hdri assets/hdri/sky_portal.hdr \
    --islands 5 --seed 9001
```

This creates:
- `FloatingCity.glb` — main glTF scene with PBR materials.
- `_LOD` meshes childed to each core mesh for level-of-detail.
- `force-field` domes and water plane with custom material tags.

### 3. Texture Atlasing & LOD Maintenance
Use `python tools/build_texture_atlas.py assets/textures assets/atlases/city_atlas.png` to stitch PBR maps. Whenever geometry changes, regenerate LODs:
```bash
python tools/generate_lods.py assets/export/FloatingCity.glb assets/export/FloatingCity_LOD.glb
```

### 4. Validation
Before loading into runtime:
```bash
python tools/validate_scene.py assets/export/FloatingCity.glb
```

### 5. Runtime Rendering
Launch:
```bash
python runtime/main.py --scene assets/export/FloatingCity.glb --size 1920x1080 --lod 0
```

The Panda3D pipeline:
- Renders into an offscreen buffer
- Computes SSAO, bloom, and tone mapping in a compositing shader
- Drives animated shield and water GLSL programs
- Exposes CLI switches for HDRI override and LOD selection
