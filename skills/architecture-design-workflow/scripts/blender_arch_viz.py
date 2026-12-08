"""Automated architectural visualization, procedural PBR materials, and AI control passes.

MIT License (clean-room implementation for ArchDesign-skill).
Blender 4.x/5.x safe:
  - Uses procedural ShaderNodeTexNoise/Brick/Voronoi (no removed Musgrave node).
  - Uses BLENDER_EEVEE on 5.x (or CYCLES) without broken EEVEE_NEXT assumptions.
  - Renders Depth and Camera-Space Normal via view_layer.material_override so it
    works cleanly across Blender 4.x and 5.x without deprecated scene.node_tree.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector


def ensure_collection(name: str, parent=None):
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    root = parent or bpy.context.scene.collection
    if coll.name not in root.children:
        root.children.link(coll)
    return coll


def _get_or_create_mat(name: str) -> tuple[bpy.types.Material, Any, Any]:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def _set_input(node, name: str, value):
    sock = node.inputs.get(name)
    if sock is not None:
        sock.default_value = value


def build_arch_material(preset: str, name: str | None = None) -> bpy.types.Material:
    """Create a lightweight procedural architectural PBR material (zero external textures)."""
    key = preset.lower()
    mat_name = name or f"MAT_Arch_{key}"
    mat, nt, bsdf = _get_or_create_mat(mat_name)
    nodes, links = nt.nodes, nt.links

    if key == "glass":
        _set_input(bsdf, "Base Color", (0.78, 0.88, 0.92, 1.0))
        _set_input(bsdf, "Roughness", 0.04)
        _set_input(bsdf, "IOR", 1.52)
        _set_input(bsdf, "Transmission Weight", 0.90)
        _set_input(bsdf, "Transmission", 0.90)
        _set_input(bsdf, "Alpha", 0.35)
    elif key == "fair_faced_concrete":
        tex_coord = nodes.new("ShaderNodeTexCoord")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 4.5
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.65
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = (0.36, 0.36, 0.35, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = (0.56, 0.56, 0.54, 1.0)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        bump.inputs["Distance"].default_value = 0.015
        links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        _set_input(bsdf, "Roughness", 0.72)
    elif key == "metal_curtain_wall":
        _set_input(bsdf, "Base Color", (0.24, 0.27, 0.30, 1.0))
        _set_input(bsdf, "Metallic", 0.88)
        _set_input(bsdf, "Roughness", 0.28)
    elif key == "stone":
        tex_coord = nodes.new("ShaderNodeTexCoord")
        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 6.0
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 12.0
        noise.inputs["Detail"].default_value = 5.0
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (0.58, 0.55, 0.49, 1.0)
        mix.inputs["B"].default_value = (0.44, 0.41, 0.36, 1.0)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.18
        links.new(tex_coord.outputs["Object"], vor.inputs["Vector"])
        links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], mix.inputs["Factor"])
        links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        links.new(vor.outputs["Distance"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        _set_input(bsdf, "Roughness", 0.68)
    elif key == "wood":
        tex_coord = nodes.new("ShaderNodeTexCoord")
        wave = nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.inputs["Scale"].default_value = 2.5
        wave.inputs["Distortion"].default_value = 4.5
        wave.inputs["Detail"].default_value = 4.0
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.28, 0.16, 0.08, 1.0)
        ramp.color_ramp.elements[1].color = (0.52, 0.33, 0.17, 1.0)
        links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])
        links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        _set_input(bsdf, "Roughness", 0.48)
    elif key == "water":
        tex_coord = nodes.new("ShaderNodeTexCoord")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.5
        noise.inputs["Detail"].default_value = 3.0
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.05
        links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        _set_input(bsdf, "Base Color", (0.05, 0.14, 0.18, 1.0))
        _set_input(bsdf, "Roughness", 0.05)
        _set_input(bsdf, "IOR", 1.333)
        _set_input(bsdf, "Transmission Weight", 0.65)
    elif key == "landscape_ground":
        tex_coord = nodes.new("ShaderNodeTexCoord")
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 0.25
        noise.inputs["Detail"].default_value = 5.0
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.14, 0.22, 0.11, 1.0)
        ramp.color_ramp.elements[1].color = (0.24, 0.31, 0.17, 1.0)
        links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        _set_input(bsdf, "Roughness", 0.88)
    elif key == "clay_white":
        _set_input(bsdf, "Base Color", (0.82, 0.81, 0.79, 1.0))
        _set_input(bsdf, "Roughness", 0.78)
    else:
        raise ValueError(f"Unknown architectural material preset: {preset!r}")
    return mat


def _make_tree_mesh(name: str = "ASSET_Tree_LowPoly") -> bpy.types.Mesh:
    mesh = bpy.data.meshes.get(name)
    if mesh:
        return mesh
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    # Trunk (0..2.2m) + faceted architectural canopy (2.2..6.2m)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.18, radius2=0.12, depth=2.2,
                          matrix=Matrix.Translation((0, 0, 1.1)))
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.9,
                              matrix=Matrix.Translation((0, 0, 4.1)) @ Matrix.Diagonal((1, 1, 1.15, 1)))
    bm.to_mesh(mesh)
    bm.free()
    mat = build_arch_material("landscape_ground", "MAT_Entourage_Foliage")
    mesh.materials.append(mat)
    return mesh


def _make_person_mesh(name: str = "ASSET_ScaleFigure_172") -> bpy.types.Mesh:
    mesh = bpy.data.meshes.get(name)
    if mesh:
        return mesh
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    # Minimal 1.72m architectural silhouette (torso + head)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.16, radius2=0.20, depth=1.42,
                          matrix=Matrix.Translation((0, 0, .71)))
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.11,
                              matrix=Matrix.Translation((0, 0, 1.58)))
    bm.to_mesh(mesh)
    bm.free()
    mat = build_arch_material("clay_white", "MAT_Entourage_Person")
    mesh.materials.append(mat)
    return mesh


def _make_bench_mesh(name: str = "ASSET_Bench") -> bpy.types.Mesh:
    mesh = bpy.data.meshes.get(name)
    if mesh:
        return mesh
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0,
                          matrix=Matrix.Translation((0, 0, .225)) @ Matrix.Diagonal((1.8, .55, .45, 1)))
    bm.to_mesh(mesh)
    bm.free()
    mat = build_arch_material("wood", "MAT_Entourage_Wood")
    mesh.materials.append(mat)
    return mesh


def scatter_entourage(spec: dict[str, Any]) -> dict[str, int]:
    """Place lightweight instanced trees, scale figures, or benches (shared mesh datablocks)."""
    coll = ensure_collection("Entourage")
    rng = random.Random(int(spec.get("seed", 42)))
    factories = {"tree": _make_tree_mesh, "person": _make_person_mesh, "bench": _make_bench_mesh}
    counts: dict[str, int] = {}

    for group in spec.get("groups", []):
        kind = str(group["kind"]).lower()
        if kind not in factories:
            raise ValueError(f"Unsupported entourage kind: {kind!r}")
        mesh = factories[kind]()
        z = float(group.get("z", 0.0))
        scale_range = group.get("scale_range", [0.9, 1.15])
        points = group.get("points")
        if not points:
            bbox = group["region_xy"]  # [xmin, ymin, xmax, ymax]
            avoid = group.get("avoid_xy")  # optional [xmin, ymin, xmax, ymax]
            n = int(group.get("count", 12))
            points = []
            for _ in range(n * 8):
                if len(points) >= n:
                    break
                x = rng.uniform(bbox[0], bbox[2])
                y = rng.uniform(bbox[1], bbox[3])
                if avoid and (avoid[0] <= x <= avoid[2] and avoid[1] <= y <= avoid[3]):
                    continue
                points.append([x, y])
        for idx, pt in enumerate(points):
            obj = bpy.data.objects.new(f"ENT_{kind}_{idx:03d}", mesh)
            obj.location = (float(pt[0]), float(pt[1]), z)
            s = rng.uniform(float(scale_range[0]), float(scale_range[1])) if kind == "tree" else 1.0
            obj.scale = (s, s, s)
            obj.rotation_euler = (0.0, 0.0, rng.uniform(0.0, 2.0 * math.pi))
            coll.objects.link(obj)
        counts[kind] = counts.get(kind, 0) + len(points)
    return counts


def apply_lighting_preset(scene: bpy.types.Scene, preset: str):
    """Configure architectural lighting preset (day, dusk, night, overcast, clay_white)."""
    key = preset.lower()
    for obj in list(scene.objects):
        if obj.type == "LIGHT" and obj.name.startswith("VIZ_"):
            bpy.data.objects.remove(obj, do_unlink=True)

    world = bpy.data.worlds.get("VIZ_World") or bpy.data.worlds.new("VIZ_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    if key in {"day", "dusk", "overcast"}:
        sky = nt.nodes.new("ShaderNodeTexSky")
        types = {item.identifier for item in sky.bl_rna.properties["sky_type"].enum_items}
        sky.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in types else "NISHITA"
        sky.sun_disc = False
        if key == "day":
            sky.sun_elevation, sky.sun_rotation = math.radians(38.0), math.radians(135.0)
            bg.inputs["Strength"].default_value = 0.85
            sun_energy, sun_color, sun_elev = 4.2, (1.0, 0.96, 0.90), 38.0
        elif key == "dusk":
            sky.sun_elevation, sky.sun_rotation = math.radians(8.0), math.radians(245.0)
            bg.inputs["Strength"].default_value = 0.45
            sun_energy, sun_color, sun_elev = 2.4, (1.0, 0.62, 0.36), 8.0
        else:  # overcast
            sky.sun_elevation, sky.sun_rotation = math.radians(48.0), math.radians(120.0)
            bg.inputs["Strength"].default_value = 1.1
            sun_energy, sun_color, sun_elev = 0.9, (0.94, 0.96, 1.0), 48.0
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
        sun = bpy.data.lights.new("VIZ_Sun", "SUN")
        sun.energy = sun_energy
        sun.color = sun_color
        sun.angle = math.radians(12.0 if key == "overcast" else 1.2)
        sun_obj = bpy.data.objects.new("VIZ_Sun", sun)
        scene.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = (math.radians(90.0 - sun_elev), 0.0, math.radians(135.0))
    elif key == "night":
        bg.inputs["Color"].default_value = (0.015, 0.025, 0.05, 1.0)
        bg.inputs["Strength"].default_value = 0.6
        moon = bpy.data.lights.new("VIZ_Moon", "SUN")
        moon.energy = 0.55
        moon.color = (0.65, 0.78, 1.0)
        moon_obj = bpy.data.objects.new("VIZ_Moon", moon)
        scene.collection.objects.link(moon_obj)
        moon_obj.rotation_euler = (math.radians(52.0), 0.0, math.radians(210.0))
    elif key == "clay_white":
        bg.inputs["Color"].default_value = (0.92, 0.93, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 0.95
        sun = bpy.data.lights.new("VIZ_ClaySun", "SUN")
        sun.energy = 2.6
        sun.angle = math.radians(6.0)
        sun_obj = bpy.data.objects.new("VIZ_ClaySun", sun)
        scene.collection.objects.link(sun_obj)
        sun_obj.rotation_euler = (math.radians(48.0), 0.0, math.radians(130.0))
        scene.view_layers[0].material_override = build_arch_material("clay_white", "MAT_Clay_Override")
    else:
        raise ValueError(f"Unsupported lighting preset: {preset!r}")


def auto_frame_camera(
    scene: bpy.types.Scene,
    preset: str = "exterior_eye",
    target_names: list[str] | None = None,
    lens_mm: float = 35.0,
) -> tuple[bpy.types.Object, float, float]:
    """Create and auto-frame an architectural camera around scene/target bounding box."""
    objs = [
        o for o in scene.objects
        if o.type == "MESH" and not o.hide_render and (not target_names or o.name in target_names)
    ]
    if not objs:
        raise ValueError("No visible mesh objects found to frame")
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    center = 0.5 * (bmin + bmax)
    diag = max((bmax - bmin).length, 5.0)

    cam_data = bpy.data.cameras.new(f"VIZ_Cam_{preset}")
    cam_data.lens = lens_mm
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = max(500.0, diag * 10.0)
    cam_obj = bpy.data.objects.new(f"VIZ_Cam_{preset}", cam_data)
    scene.collection.objects.link(cam_obj)

    key = preset.lower()
    if key == "exterior_eye":
        eye = Vector((bmin.x - diag * 0.55, bmin.y - diag * 0.65, bmin.z + 1.65))
        aim = Vector((center.x, center.y, center.z + 0.5))
    elif key == "aerial_axon":
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = diag * 1.15
        eye = center + Vector((-diag, -diag, diag * 0.95))
        aim = center
    elif key == "section_perspective":
        eye = Vector((center.x, bmin.y - diag * 0.65, center.z))
        aim = center
        # Use camera clip_start to slice cleanly through mid-plane without destructive geometry edits
        cam_data.clip_start = max(0.5, (center - eye).length * 0.85)
    elif key == "interior_eye":
        eye = Vector((bmin.x + (bmax.x - bmin.x) * 0.25, center.y, bmin.z + 1.65))
        aim = Vector((bmax.x - (bmax.x - bmin.x) * 0.15, center.y, bmin.z + 2.2))
        cam_data.lens = 24.0
    else:
        raise ValueError(f"Unsupported camera preset: {preset!r}")

    cam_obj.location = eye
    cam_obj.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj
    dist = (aim - eye).length
    return cam_obj, max(0.5, dist - diag * 0.6), dist + diag * 0.8


def _build_depth_override_mat(near_m: float, far_m: float) -> bpy.types.Material:
    mat, nt, _ = _get_or_create_mat("MAT_Pass_Depth")
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    cam_data = nodes.new("ShaderNodeCameraData")
    mrange = nodes.new("ShaderNodeMapRange")
    mrange.clamp = True
    mrange.inputs["From Min"].default_value = near_m
    mrange.inputs["From Max"].default_value = far_m
    # Near = white (1.0), Far = black (0.0) for ControlNet Depth compatibility
    mrange.inputs["To Min"].default_value = 1.0
    mrange.inputs["To Max"].default_value = 0.0
    links.new(cam_data.outputs["View Z Depth"], mrange.inputs["Value"])
    links.new(mrange.outputs["Result"], emit.inputs["Color"])
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def _build_camera_normal_override_mat() -> bpy.types.Material:
    mat, nt, _ = _get_or_create_mat("MAT_Pass_Normal")
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    geom = nodes.new("ShaderNodeNewGeometry")
    vtrans = nodes.new("ShaderNodeVectorTransform")
    vtrans.vector_type = "NORMAL"
    vtrans.convert_from = "WORLD"
    vtrans.convert_to = "CAMERA"
    # Map [-1, 1] -> [0, 1] via VectorMath MULTIPLY_ADD (0.5, 0.5)
    vm = nodes.new("ShaderNodeVectorMath")
    vm.operation = "MULTIPLY_ADD"
    vm.inputs[1].default_value = (0.5, 0.5, 0.5)
    vm.inputs[2].default_value = (0.5, 0.5, 0.5)
    links.new(geom.outputs["Normal"], vtrans.inputs["Vector"])
    links.new(vtrans.outputs["Vector"], vm.inputs[0])
    links.new(vm.outputs["Vector"], emit.inputs["Color"])
    links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def _write_lineart(depth_path: Path, normal_path: Path, target: Path) -> None:
    """Extract contours and normal discontinuities from the same camera and pixels."""
    import numpy as np
    from reference_edit_core import sobel_edge_map

    layers = []
    for path, channels in ((depth_path, (0,)), (normal_path, (0, 1, 2))):
        image = bpy.data.images.load(str(path), check_existing=False)
        try:
            image.colorspace_settings.name = "Non-Color"
            width, height = image.size
            data = np.empty(width * height * 4, dtype=np.float32)
            image.pixels.foreach_get(data)
            rgb = data.reshape(height, width, 4)
            layers.extend(sobel_edge_map(rgb[:, :, n] * 255) for n in channels)
        finally:
            bpy.data.images.remove(image)
    gray = 1 - np.maximum.reduce(layers).astype(np.float32) / 255
    rgba = np.ones((height, width, 4), dtype=np.float32)
    rgba[:, :, :3] = gray[:, :, None]
    image = bpy.data.images.new("VIZ_Lineart", width, height, alpha=False)
    try:
        image.pixels.foreach_set(rgba.ravel())
        image.filepath_raw = str(target)
        image.file_format = "PNG"
        image.save()
    finally:
        bpy.data.images.remove(image)


def render_with_passes(
    scene: bpy.types.Scene,
    out_dir: Path,
    prefix: str,
    passes: list[str],
    near_m: float,
    far_m: float,
    samples: int = 32,
    pixels: tuple[int, int] = (1280, 720),
) -> dict[str, str]:
    """Render requested architectural beauty and AI control passes (4.x/5.x safe)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = int(pixels[0]), int(pixels[1])
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    vl = scene.view_layers[0]
    orig_override = vl.material_override
    orig_transform = scene.view_settings.view_transform
    orig_freestyle = scene.render.use_freestyle
    orig_transparent = scene.render.film_transparent
    orig_world = scene.world
    control_world = bpy.data.worlds.new("VIZ_Control_Background")
    control_world.use_nodes = True
    background = next(node for node in control_world.node_tree.nodes if node.type == "BACKGROUND")
    background.inputs["Color"].default_value = (0, 0, 0, 1)
    requested = dict.fromkeys(key.lower() for key in passes)
    if requested.keys() - {"beauty", "depth", "normal", "lineart"}:
        raise ValueError(f"Unsupported render pass in {passes!r}")
    needed = {key: out_dir / f"{prefix}_{key}.png" for key in requested if key != "lineart"}
    sidecars = TemporaryDirectory(prefix=".lineart-", dir=out_dir) if "lineart" in requested else None
    if sidecars:
        for key in ("depth", "normal"):
            needed.setdefault(key, Path(sidecars.name) / f"{key}.png")
    outputs: dict[str, str] = {}

    try:
        scene.render.use_freestyle = False
        scene.render.film_transparent = False
        for key, target_path in needed.items():
            scene.render.filepath = str(target_path)
            scene.world = orig_world if key == "beauty" else control_world
            scene.cycles.use_denoising = key == "beauty"
            if key == "beauty":
                vl.material_override = orig_override
                scene.view_settings.view_transform = "AgX"
                scene.cycles.samples = int(samples)
            elif key == "depth":
                vl.material_override = _build_depth_override_mat(near_m, far_m)
                scene.view_settings.view_transform = "Raw"
                scene.cycles.samples = 4
            elif key == "normal":
                vl.material_override = _build_camera_normal_override_mat()
                scene.view_settings.view_transform = "Raw"
                scene.cycles.samples = 4
            res = bpy.ops.render.render(write_still=True)
            if "FINISHED" not in res or not target_path.is_file():
                raise RuntimeError(f"Render failed for pass {key}")
            if key in requested:
                outputs[key] = str(target_path)
        if sidecars:
            target_path = out_dir / f"{prefix}_lineart.png"
            _write_lineart(needed["depth"], needed["normal"], target_path)
            outputs["lineart"] = str(target_path)
    finally:
        vl.material_override = orig_override
        scene.view_settings.view_transform = orig_transform
        scene.render.use_freestyle = orig_freestyle
        scene.render.film_transparent = orig_transparent
        scene.cycles.use_denoising = True
        scene.world = orig_world
        bpy.data.worlds.remove(control_world)
        if sidecars:
            sidecars.cleanup()
    return outputs


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input .blend file")
    parser.add_argument("config", type=Path, help="Visualization config JSON")
    parser.add_argument("output_dir", type=Path, help="Directory for rendered PNGs and optional .blend")
    parser.add_argument("--save-blend", type=Path, default=None, help="Optional path to save styled .blend")
    args = parser.parse_args(argv)

    bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))

    assigned = {}
    for obj_name, mat_preset in cfg.get("materials", {}).items():
        obj = scene.objects.get(obj_name)
        if obj is None or obj.type != "MESH":
            continue
        mat = build_arch_material(mat_preset)
        if obj.data.materials:
            obj.data.materials[0] = mat
        else:
            obj.data.materials.append(mat)
        assigned[obj_name] = mat.name

    entourage_counts = scatter_entourage(cfg["entourage"]) if "entourage" in cfg else {}
    apply_lighting_preset(scene, cfg.get("lighting", "day"))

    cam_cfg = cfg.get("camera", {})
    _, near_m, far_m = auto_frame_camera(
        scene,
        preset=cam_cfg.get("preset", "exterior_eye"),
        target_names=cam_cfg.get("targets"),
        lens_mm=float(cam_cfg.get("lens_mm", 35.0)),
    )
    renders = {}
    if cfg.get("passes"):
        renders = render_with_passes(
            scene,
            args.output_dir.resolve(),
            prefix=cfg.get("prefix", "view"),
            passes=cfg["passes"],
            near_m=float(cfg.get("depth_near_m", near_m)),
            far_m=float(cfg.get("depth_far_m", far_m)),
            samples=int(cfg.get("samples", 32)),
            pixels=tuple(cfg.get("pixels", [1280, 720])),
        )
    if args.save_blend:
        sb = args.save_blend.resolve()
        if bpy.ops.wm.save_as_mainfile(filepath=str(sb)) != {"FINISHED"}:
            raise RuntimeError(f"Could not save {sb}")

    print("@@JSON@@" + json.dumps({
        "blender_version": bpy.app.version_string,
        "assigned_materials": assigned,
        "entourage": entourage_counts,
        "renders": renders,
    }, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
