"""
FloatingCity-HiRender: Blender procedural scene generator.

Run inside Blender:

    blender --background --python blender/procedural_floating_city.py -- \
        --output assets/export/FloatingCity.glb \
        --texture-dir assets/textures \
        --hdri assets/hdri/sky_portal.hdr
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import bmesh
import bpy
import mathutils

# ---------------------------------------------------------------------------
# Configuration dataclasses
# ---------------------------------------------------------------------------


@dataclass
class DistrictProfile:
    name: str
    building_count: int
    height_range: Tuple[float, float]
    footprint_radius: float
    hue_offset: float
    has_pads: bool = False
    add_gardens: bool = False


@dataclass
class GeneratorConfig:
    output: Path
    texture_dir: Path
    hdri: Path
    seed: int
    island_count: int
    district_profiles: List[DistrictProfile]
    export_debug_dump: Path | None = None


# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------


def parse_args() -> GeneratorConfig:
    if "--" in sys.argv:
        cli_args = sys.argv[sys.argv.index("--") + 1 :]
    else:
        cli_args = []

    parser = argparse.ArgumentParser(description="Procedurally generate a floating city scene.")
    parser.add_argument("--output", default="assets/export/FloatingCity.glb", type=Path)
    parser.add_argument("--texture-dir", default="assets/textures", type=Path)
    parser.add_argument("--hdri", default="assets/hdri/sky_portal.hdr", type=Path)
    parser.add_argument("--seed", default=1337, type=int)
    parser.add_argument("--islands", default=4, type=int)
    parser.add_argument("--export-debug-json", default=None, type=Path)

    args = parser.parse_args(cli_args)

    district_profiles = [
        DistrictProfile("residential", 24, (8.0, 18.0), 48.0, 0.1, add_gardens=True),
        DistrictProfile("research", 12, (20.0, 36.0), 32.0, 0.55),
        DistrictProfile("cargo", 16, (10.0, 24.0), 56.0, -0.05, has_pads=True),
        DistrictProfile("aeroponics", 10, (12.0, 14.0), 44.0, 0.35, add_gardens=True),
    ]

    return GeneratorConfig(
        output=args.output,
        texture_dir=args.texture_dir,
        hdri=args.hdri,
        seed=args.seed,
        island_count=args.islands,
        district_profiles=district_profiles,
        export_debug_dump=args.export_debug_json,
    )


def ensure_directory(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix:
        path.parent.mkdir(parents=True, exist_ok=True)
    else:
        path.mkdir(parents=True, exist_ok=True)


def log(message: str) -> None:
    print(f"[FloatingCity] {message}")


# ---------------------------------------------------------------------------
# Scene housekeeping
# ---------------------------------------------------------------------------


def clean_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for image in bpy.data.images:
        if image.users == 0 and image.filepath == "":
            bpy.data.images.remove(image)
    for mat in bpy.data.materials:
        if mat.users == 0:
            bpy.data.materials.remove(mat)

    # Ensure world exists
    if bpy.data.worlds:
        world = bpy.data.worlds[0]
    else:
        world = bpy.data.worlds.new("FloatingCityWorld")
    bpy.context.scene.world = world


# ---------------------------------------------------------------------------
# Texture and material utilities
# ---------------------------------------------------------------------------


def ensure_texture(texture_dir: Path, name: str, generator) -> Path:
    ensure_directory(texture_dir)
    filepath = texture_dir / f"{name}.png"
    if filepath.exists():
        return filepath

    width = 1024
    height = 1024
    image = bpy.data.images.new(name=name, width=width, height=height, alpha=False, float_buffer=False)
    pixels = [0.0] * (width * height * 4)
    generator(width, height, pixels)
    image.pixels[:] = pixels
    image.filepath_raw = str(filepath)
    image.file_format = "PNG"
    image.save()
    image.user_clear()
    bpy.data.images.remove(image)
    return filepath


def texture_generators():
    def base_color(width, height, pixels):
        for y in range(height):
            for x in range(width):
                idx = (y * width + x) * 4
                t = y / height
                r = 0.25 + 0.45 * t
                g = 0.32 + 0.3 * (1 - t)
                b = 0.38 + 0.28 * t
                pixels[idx : idx + 4] = [r, g, b, 1.0]

    def metallic(width, height, pixels):
        for y in range(height):
            for x in range(width):
                idx = (y * width + x) * 4
                shade = 0.2 + 0.8 * ((x + y) % 64) / 64.0
                pixels[idx : idx + 4] = [shade, shade, shade, 1.0]

    def roughness(width, height, pixels):
        for y in range(height):
            for x in range(width):
                idx = (y * width + x) * 4
                noise = random.Random(x * 928371 + y * 1231).random() * 0.25
                value = 0.4 + noise
                pixels[idx : idx + 4] = [value, value, value, 1.0]

    def normal(width, height, pixels):
        for y in range(height):
            for x in range(width):
                idx = (y * width + x) * 4
                u = (x / width) * 2.0 - 1.0
                v = (y / height) * 2.0 - 1.0
                length = max(math.sqrt(u * u + v * v), 1e-5)
                nx = 0.5 + 0.5 * (u / length * 0.1)
                ny = 0.5 + 0.5 * (v / length * 0.1)
                pixels[idx : idx + 4] = [nx, ny, 1.0, 1.0]

    return {
        "BaseColor": base_color,
        "Metallic": metallic,
        "Roughness": roughness,
        "Normal": normal,
    }


def create_material(name: str, texture_dir: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    principled = nodes.new("ShaderNodeBsdfPrincipled")
    output.location = (400, 0)
    principled.location = (120, 0)
    links.new(principled.outputs["BSDF"], output.inputs["Surface"])

    tex_paths = {
        "baseColor": ensure_texture(texture_dir, "BaseColor", texture_generators()["BaseColor"]),
        "metallic": ensure_texture(texture_dir, "Metallic", texture_generators()["Metallic"]),
        "roughness": ensure_texture(texture_dir, "Roughness", texture_generators()["Roughness"]),
        "normal": ensure_texture(texture_dir, "Normal", texture_generators()["Normal"]),
    }

    tex_nodes: Dict[str, bpy.types.ShaderNodeTexImage] = {}
    offset_x = -280
    for label, path in tex_paths.items():
        node = nodes.new("ShaderNodeTexImage")
        node.location = (offset_x, 200 if label == "baseColor" else 0 if label == "metallic" else -200)
        node.image = bpy.data.images.load(filepath=str(path))
        node.label = label
        tex_nodes[label] = node

    links.new(tex_nodes["baseColor"].outputs["Color"], principled.inputs["Base Color"])
    links.new(tex_nodes["metallic"].outputs["Color"], principled.inputs["Metallic"])
    links.new(tex_nodes["roughness"].outputs["Color"], principled.inputs["Roughness"])

    normal_map = nodes.new("ShaderNodeNormalMap")
    normal_map.location = (-80, -320)
    links.new(normal_map.outputs["Normal"], principled.inputs["Normal"])
    links.new(tex_nodes["normal"].outputs["Color"], normal_map.inputs["Color"])

    return mat


def create_forcefield_material(texture_dir: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new("ForceFieldShield")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (400, 0)
    emission = nodes.new("ShaderNodeEmission")
    emission.location = (120, 0)
    links.new(emission.outputs["Emission"], output.inputs["Surface"])

    tex = nodes.new("ShaderNodeTexNoise")
    tex.location = (-120, 60)
    tex.inputs["Scale"].default_value = 12.0
    tex.inputs["Detail"].default_value = 16.0
    tex.inputs["Roughness"].default_value = 0.55
    links.new(tex.outputs["Fac"], emission.inputs["Strength"])

    color_ramp = nodes.new("ShaderNodeValToRGB")
    color_ramp.color_ramp.elements[0].color = (0.1, 0.6, 0.9, 1.0)
    color_ramp.color_ramp.elements[1].color = (0.6, 0.9, 1.0, 1.0)
    color_ramp.location = (0, 200)
    links.new(tex.outputs["Fac"], color_ramp.inputs["Fac"])
    links.new(color_ramp.outputs["Color"], emission.inputs["Color"])

    transparent = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    mix.location = (240, -160)

    fresnel = nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.33
    fresnel.location = (0, -160)
    links.new(fresnel.outputs["Fac"], mix.inputs["Fac"])
    links.new(emission.outputs["Emission"], mix.inputs[2])
    links.new(transparent.outputs["BSDF"], mix.inputs[1])
    links.new(mix.outputs["Shader"], output.inputs["Surface"])

    mat.blend_method = "BLEND"
    mat.shadow_method = "NONE"
    return mat


def create_water_material(texture_dir: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new("SkyHarborWater")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (0, 0)
    shader.inputs["Transmission"].default_value = 1.0
    shader.inputs["Roughness"].default_value = 0.01
    shader.inputs["IOR"].default_value = 1.33
    shader.inputs["Base Color"].default_value = (0.05, 0.16, 0.23, 1.0)
    shader.inputs["Specular"].default_value = 0.8
    output.location = (220, 0)
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    return mat


# ---------------------------------------------------------------------------
# Geometry generation helpers
# ---------------------------------------------------------------------------


def set_active_collection(collection: bpy.types.Collection) -> None:
    view_layer = bpy.context.view_layer
    stack = [view_layer.layer_collection]
    target_layer = None
    while stack:
        layer = stack.pop()
        if layer.collection == collection:
            target_layer = layer
            break
        stack.extend(layer.children)
    if target_layer is None:
        raise RuntimeError(f"Could not find layer for collection {collection.name}")
    view_layer.active_layer_collection = target_layer


def unlink_from_all_collections(obj: bpy.types.Object) -> None:
    for coll in list(obj.users_collection):
        coll.objects.unlink(obj)


def add_object(obj: bpy.types.Object, collection: bpy.types.Collection) -> None:
    unlink_from_all_collections(obj)
    collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)


def create_island_mesh(name: str, radius: float, vertical_scale: float) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=radius)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.scale[2] = vertical_scale
    return obj


def apply_displacement(obj: bpy.types.Object, strength: float, mid_level: float = 0.0) -> None:
    tex = bpy.data.textures.new(f"{obj.name}_Displace", type="MUSGRAVE")
    tex.noise_scale = 2.5
    tex.musgrave_type = "RIDGED_MULTIFRACTAL"
    tex.octaves = 5
    tex.dimension = 1.2

    mod = obj.modifiers.new(name="Displace", type="DISPLACE")
    mod.texture = tex
    mod.strength = strength
    mod.mid_level = mid_level
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def create_lod_variants(obj: bpy.types.Object, decimate_levels: Sequence[float], collection: bpy.types.Collection) -> None:
    for i, ratio in enumerate(decimate_levels, start=1):
        lod_obj = obj.copy()
        lod_obj.data = obj.data.copy()
        lod_obj.name = f"{obj.name}_LOD{i}"
        decimate = lod_obj.modifiers.new(name="Decimate", type="DECIMATE")
        decimate.ratio = ratio
        unlink_from_all_collections(lod_obj)
        collection.objects.link(lod_obj)
        bpy.context.view_layer.objects.active = lod_obj
        bpy.ops.object.modifier_apply(modifier=decimate.name)
        lod_obj["lod_index"] = i
        lod_obj.parent = obj
        lod_obj.matrix_parent_inverse = obj.matrix_world.inverted()
        lod_obj.hide_render = True


def scatter_objects(
    prototype: bpy.types.Object,
    count: int,
    radius: float,
    height_offset: float,
    height_range: Tuple[float, float],
    random_seed: int,
    district: str,
    base_material: bpy.types.Material,
    collection: bpy.types.Collection,
) -> List[bpy.types.Object]:
    rng = random.Random(random_seed)
    spawned = []
    for i in range(count):
        angle = rng.uniform(0, math.tau)
        distance = rng.uniform(radius * 0.2, radius)
        x = math.cos(angle) * distance
        y = math.sin(angle) * distance
        height = rng.uniform(*height_range)

        obj = prototype.copy()
        obj.data = prototype.data.copy()
        obj.location = (x, y, height_offset + height / 2.0)
        obj.scale = (rng.uniform(3.0, 6.0), rng.uniform(3.0, 6.0), height / 2.0)
        obj.rotation_euler = (0.0, 0.0, rng.uniform(0, math.tau))
        obj.name = f"{district}_Building_{i:02d}"
        obj["district"] = district
        obj["height"] = height
        obj.data.materials.clear()
        obj.data.materials.append(base_material)
        unlink_from_all_collections(obj)
        collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        spawned.append(obj)

        create_lod_variants(obj, [0.5, 0.2], collection)

    return spawned


def create_building_prototype() -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    prototype = bpy.context.active_object
    prototype.name = "BuildingPrototype"
    bevel = prototype.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.08
    bevel.segments = 2
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    return prototype


def create_island_districts(
    island_obj: bpy.types.Object,
    profiles: Sequence[DistrictProfile],
    base_material: bpy.types.Material,
    rng: random.Random,
    collection: bpy.types.Collection,
) -> List[bpy.types.Object]:
    prototype = create_building_prototype()
    generated: List[bpy.types.Object] = []
    for profile in profiles:
        district_seed = rng.randint(0, 10_000)
        log(f"Creating district {profile.name} with seed {district_seed}")
        buildings = scatter_objects(
            prototype=prototype,
            count=profile.building_count,
            radius=profile.footprint_radius,
            height_offset=island_obj.location[2] + rng.uniform(6.0, 12.0),
            height_range=profile.height_range,
            random_seed=district_seed,
            district=profile.name,
            base_material=base_material,
            collection=collection,
        )
        generated.extend(buildings)

    bpy.data.objects.remove(prototype, do_unlink=True)
    return generated


def add_garden_rings(island: bpy.types.Object, radius: float, seed: int, collection: bpy.types.Collection) -> None:
    rng = random.Random(seed)
    set_active_collection(collection)
    for i in range(3):
        bpy.ops.curve.primitive_bezier_circle_add(radius=radius * rng.uniform(0.5, 1.0))
        curve = bpy.context.active_object
        curve.name = f"GardenRing_{i}"
        curve.data.fill_mode = "FULL"
        curve.data.bevel_depth = 0.6
        curve.location = island.location + mathutils.Vector((0, 0, rng.uniform(4.0, 6.0)))
        curve.rotation_euler = (0.0, 0.0, rng.uniform(0, math.tau))
        unlink_from_all_collections(curve)
        collection.objects.link(curve)


def add_landing_pads(island: bpy.types.Object, radius: float, seed: int, collection: bpy.types.Collection) -> None:
    rng = random.Random(seed)
    set_active_collection(collection)
    for i in range(4):
        bpy.ops.mesh.primitive_cylinder_add(radius=6.5, depth=1.0)
        pad = bpy.context.active_object
        pad.name = f"CargoPad_{i}"
        angle = (math.tau / 4.0) * i + rng.uniform(-0.2, 0.2)
        distance = radius * 1.2
        offset = mathutils.Vector((math.cos(angle) * distance, math.sin(angle) * distance, island.location[2] + 4.0))
        pad.location = offset
        pad.scale[2] = 0.2
        unlink_from_all_collections(pad)
        collection.objects.link(pad)


def add_transit_bridge(start: mathutils.Vector, end: mathutils.Vector, name: str, collection: bpy.types.Collection) -> None:
    curve_data = bpy.data.curves.new(name=name, type="CURVE")
    curve_data.dimensions = "3D"
    spline = curve_data.splines.new(type="BEZIER")
    spline.bezier_points.add(1)
    spline.bezier_points[0].co = start
    spline.bezier_points[1].co = end
    ctrl_offset = (end - start) * 0.45 + mathutils.Vector((0, 0, 18.0))
    spline.bezier_points[0].handle_right = start + ctrl_offset
    spline.bezier_points[1].handle_left = end - ctrl_offset
    spline.bezier_points[0].handle_left_type = spline.bezier_points[1].handle_left_type = "AUTO"
    spline.bezier_points[0].handle_right_type = spline.bezier_points[1].handle_right_type = "AUTO"

    curve_obj = bpy.data.objects.new(name, curve_data)
    curve_data.bevel_depth = 1.5
    curve_data.bevel_resolution = 4
    curve_data.extrude = 0.2
    collection.objects.link(curve_obj)


# ---------------------------------------------------------------------------
# Scene setup
# ---------------------------------------------------------------------------


def setup_world_lighting(hdri_path: Path) -> None:
    ensure_directory(hdri_path)
    world = bpy.context.scene.world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()

    bg = nodes.new(type="ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.2
    env = nodes.new(type="ShaderNodeTexEnvironment")
    light = nodes.new(type="ShaderNodeLightPath")
    mix = nodes.new(type="ShaderNodeMixShader")
    output = nodes.new(type="ShaderNodeOutputWorld")

    env.location = (-600, 0)
    light.location = (-400, -120)
    bg.location = (-200, 0)
    mix.location = (100, 0)
    output.location = (320, 0)

    if hdri_path.exists():
        env.image = bpy.data.images.load(str(hdri_path))
    else:
        env.image = generate_hdri_placeholder(hdri_path)

    links.new(env.outputs["Color"], bg.inputs["Color"])
    links.new(bg.outputs["Background"], mix.inputs[2])
    links.new(light.outputs["Is Camera Ray"], mix.inputs["Fac"])
    links.new(bg.outputs["Background"], mix.inputs[1])
    links.new(mix.outputs["Shader"], output.inputs["Surface"])

    bpy.context.scene.eevee.use_bloom = True
    bpy.context.scene.eevee.use_ssr = True
    bpy.context.scene.eevee.use_ssao = True


def generate_hdri_placeholder(path: Path) -> bpy.types.Image:
    import numpy as np

    ensure_directory(path)
    width = 1024
    height = 512
    data = np.zeros((height, width, 3), dtype=np.float32)
    for y in range(height):
        for x in range(width):
            t = y / height
            data[y, x, 0] = 0.12 + 0.6 * (1 - t)
            data[y, x, 1] = 0.15 + 0.55 * (1 - t)
            data[y, x, 2] = 0.2 + 0.5 * (1 - t) + 0.1 * math.sin(x / width * math.tau * 4)
    import imageio

    imageio.imwrite(path, data, format="HDR-FI")
    image = bpy.data.images.load(str(path))
    return image


def create_water_plane(collection: bpy.types.Collection, water_material: bpy.types.Material) -> bpy.types.Object:
    set_active_collection(collection)
    bpy.ops.mesh.primitive_plane_add(size=1024.0, location=(0, 0, 0))
    plane = bpy.context.active_object
    plane.name = "UpperWater"
    plane.data.materials.append(water_material)
    unlink_from_all_collections(plane)
    collection.objects.link(plane)
    return plane


def create_force_field_shell(target: bpy.types.Object, material: bpy.types.Material, collection: bpy.types.Collection) -> None:
    set_active_collection(collection)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.2, location=target.location)
    shell = bpy.context.active_object
    shell.name = f"{target.name}_ForceField"
    shell.scale = mathutils.Vector((1.4, 1.4, 0.9))
    shell.parent = target
    for poly in shell.data.polygons:
        poly.material_index = 0
    shell.data.materials.append(material)
    shell.display_type = "WIRE"
    unlink_from_all_collections(shell)
    collection.objects.link(shell)


# ---------------------------------------------------------------------------
# Export utilities
# ---------------------------------------------------------------------------


def export_scene(config: GeneratorConfig) -> None:
    ensure_directory(config.output)
    bpy.ops.export_scene.gltf(
        filepath=str(config.output),
        export_format="GLB",
        export_texcoords=True,
        export_normals=True,
        export_yup=True,
        export_tangents=True,
        export_lights=True,
        export_cameras=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        # Base exporter picks up LOD variants automatically when parented
    )
    log(f"Exported glTF to {config.output}")


def dump_debug_metadata(config: GeneratorConfig, metadata: Dict) -> None:
    if not config.export_debug_dump:
        return
    ensure_directory(config.export_debug_dump)
    config.export_debug_dump.write_text(json.dumps(metadata, indent=2))


# ---------------------------------------------------------------------------
# Main generation routine
# ---------------------------------------------------------------------------


def main() -> None:
    config = parse_args()
    random.seed(config.seed)
    log(f"Starting generation seed={config.seed} islands={config.island_count}")

    ensure_directory(config.texture_dir)
    ensure_directory(config.output)
    if config.export_debug_dump:
        ensure_directory(config.export_debug_dump)

    clean_scene()

    master_collection = bpy.data.collections.new("FloatingCity")
    bpy.context.scene.collection.children.link(master_collection)
    set_active_collection(master_collection)

    base_material = create_material("CityCompositeMaterial", config.texture_dir)
    water_material = create_water_material(config.texture_dir)
    force_field_material = create_forcefield_material(config.texture_dir)

    setup_world_lighting(config.hdri)

    islands: List[bpy.types.Object] = []
    metadata: Dict[str, Dict] = {"islands": []}

    # Generate islands
    for idx in range(config.island_count):
        radius = random.uniform(40.0, 64.0)
        vertical_scale = random.uniform(0.6, 1.4)
        island = create_island_mesh(f"Island_{idx}", radius, vertical_scale)
        island.location = (
            random.uniform(-220.0, 220.0),
            random.uniform(-220.0, 220.0),
            random.uniform(32.0, 120.0),
        )
        add_object(island, master_collection)
        apply_displacement(island, strength=random.uniform(12.0, 22.0))
        island.data.materials.append(base_material)
        island["district_core"] = True
        create_lod_variants(island, [0.35, 0.12], master_collection)
        islands.append(island)

        districts = create_island_districts(island, config.district_profiles, base_material, random, master_collection)

        metadata["islands"].append(
            {
                "name": island.name,
                "location": list(island.location),
                "radius": radius,
                "districts": sorted({obj.get("district", "unknown") for obj in districts}),
            }
        )

        for profile in config.district_profiles:
            if profile.add_gardens:
                add_garden_rings(island, profile.footprint_radius * 0.85, random.randint(0, 9999), master_collection)
            if profile.has_pads:
                add_landing_pads(island, profile.footprint_radius, random.randint(0, 9999), master_collection)

        create_force_field_shell(island, force_field_material, master_collection)

    # Transit bridges
    for a, b in zip(islands, islands[1:] + islands[:1]):
        add_transit_bridge(a.location + mathutils.Vector((0, 0, 12.0)), b.location + mathutils.Vector((0, 0, 12.0)), f"Bridge_{a.name}_{b.name}", master_collection)

    create_water_plane(master_collection, water_material)

    # Add camera
    bpy.ops.object.camera_add(location=(120.0, -180.0, 180.0))
    camera = bpy.context.active_object
    camera.data.lens = 35
    camera.rotation_euler = (math.radians(60), 0.0, math.radians(35))
    camera.name = "FloatingCity_Camera"
    unlink_from_all_collections(camera)
    master_collection.objects.link(camera)

    # Add sun light
    bpy.ops.object.light_add(type="SUN", radius=1.0, location=(220.0, -80.0, 240.0))
    sun = bpy.context.active_object
    sun.data.energy = 5.5
    sun.rotation_euler = (math.radians(55), math.radians(15), math.radians(20))
    sun.name = "FloatingCity_Sun"
    unlink_from_all_collections(sun)
    master_collection.objects.link(sun)

    export_scene(config)
    dump_debug_metadata(config, metadata)
    log("Generation complete.")


if __name__ == "__main__":
    main()
