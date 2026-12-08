"""Combinable architectural massing and form-generation batch script for Blender.

MIT License (clean-room implementation for ArchDesign-skill).
Run inside Blender with --background --python scripts/blender_massing.py -- ops.json out.blend.
All dimensions are world-space metres (Z-up). Uses Blender 4.x/5.x safe APIs.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def ensure_collection(name: str, parent=None):
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    root = parent or bpy.context.scene.collection
    if coll.name not in root.children:
        root.children.link(coll)
    return coll


def _apply_auto_smooth(obj, angle_deg: float = 35.0):
    """Blender 4.x/5.x compatible smooth shading (mesh.use_auto_smooth was removed)."""
    mesh = obj.data
    if not isinstance(mesh, bpy.types.Mesh):
        return
    if hasattr(mesh, "shade_smooth"):
        mesh.shade_smooth()
    else:
        for poly in mesh.polygons:
            poly.use_smooth = True
    # Mark sharp edges above threshold via mesh attribute (works headless without bpy.ops)
    angle_rad = math.radians(angle_deg)
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.edges.ensure_lookup_table()
        sharp_flags = [
            (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > angle_rad)
            for e in bm.edges
        ]
    finally:
        bm.free()
    attr = mesh.attributes.get("sharp_edge") or mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    if len(attr.data) == len(sharp_flags):
        attr.data.foreach_set("value", sharp_flags)


def _resample_ring(points: list[list[float]], count: int, closed: bool = True) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 3 or len(pts) < 2:
        raise ValueError("Section ring must be a list of [x, y, z] points (len >= 2)")
    seq = np.vstack([pts, pts[:1]]) if closed else pts
    segs = np.linalg.norm(np.diff(seq, axis=0), axis=1)
    cum = np.concatenate(([0.0], np.cumsum(segs)))
    total = float(cum[-1])
    if total < 1e-9:
        return np.repeat(pts[:1], count, axis=0)
    targets = np.linspace(0.0, total, count, endpoint=not closed)
    out = np.empty((count, 3), dtype=np.float64)
    for axis in range(3):
        out[:, axis] = np.interp(targets, cum, seq[:, axis])
    return out


def _tag_ground_vg(obj, z_tol: float = 0.05, vg_name: str = "VG_FIXED_GROUND"):
    vg = obj.vertex_groups.get(vg_name) or obj.vertex_groups.new(name=vg_name)
    vg.lock_weight = True
    indices = [v.index for v in obj.data.vertices if (obj.matrix_world @ v.co).z <= z_tol]
    if indices:
        vg.add(indices, 1.0, "REPLACE")
    return vg


def op_non_ortho_extrude(spec: dict[str, Any], coll) -> bpy.types.Object:
    """Extrude an arbitrary 2D footprint polygon with optional taper, twist, and roof slope."""
    name = str(spec["name"])
    footprint = spec["footprint"]
    if len(footprint) < 3:
        raise ValueError(f"{name}: footprint requires at least 3 [x, y] vertices")
    base_z = float(spec.get("base_z", 0.0))
    height = float(spec["height"])
    steps = max(1, int(spec.get("z_steps", 4)))
    taper = float(spec.get("taper", 1.0))  # top scale relative to base
    twist_deg = float(spec.get("twist_deg", 0.0))
    roof_slope = spec.get("roof_slope", [0.0, 0.0])  # [dz/dx, dz/dy]

    xy = np.asarray(footprint, dtype=np.float64)
    cx, cy = float(xy[:, 0].mean()), float(xy[:, 1].mean())
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    rings = []
    for k in range(steps + 1):
        t = k / steps
        s = 1.0 + (taper - 1.0) * t
        ang = math.radians(twist_deg * t)
        ca, sa = math.cos(ang), math.sin(ang)
        ring = []
        for px, py in xy:
            dx, dy = (px - cx) * s, (py - cy) * s
            rx = cx + dx * ca - dy * sa
            ry = cy + dx * sa + dy * ca
            dz_slope = (float(roof_slope[0]) * (rx - cx) + float(roof_slope[1]) * (ry - cy)) * t
            ring.append(bm.verts.new((rx, ry, base_z + height * t + dz_slope)))
        rings.append(ring)

    n = len(xy)
    for k in range(steps):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    if spec.get("cap_bottom", True):
        bm.faces.new(list(reversed(rings[0])))
    if spec.get("cap_top", True):
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    _tag_ground_vg(obj, z_tol=base_z + 0.05)
    _apply_auto_smooth(obj)
    return obj


def op_multi_section_loft(spec: dict[str, Any], coll) -> bpy.types.Object:
    """Loft a continuous shell or solid across arbitrary ordered 3D cross-sections."""
    name = str(spec["name"])
    sections = spec["sections"]
    if len(sections) < 2:
        raise ValueError(f"{name}: loft requires at least 2 sections")
    closed_section = bool(spec.get("closed_section", True))
    samples = max(4, int(spec.get("samples_per_section", max(len(s) for s in sections))))

    rings_np = [_resample_ring(sec, samples, closed=closed_section) for sec in sections]
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    rings = [[bm.verts.new(tuple(pt)) for pt in ring] for ring in rings_np]

    n_seg = samples if closed_section else samples - 1
    for k in range(len(rings) - 1):
        for i in range(n_seg):
            j = (i + 1) % samples
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))

    if closed_section and spec.get("cap_ends", False):
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    if spec.get("subsurf_levels", 0) > 0:
        mod = obj.modifiers.new("SubSurf", "SUBSURF")
        mod.levels = int(spec["subsurf_levels"])
        mod.render_levels = int(spec.get("subsurf_render_levels", mod.levels + 1))
    if spec.get("thickness_m", 0.0) > 0.0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = float(spec["thickness_m"])
        sol.offset = float(spec.get("solidify_offset", -1.0))
    _tag_ground_vg(obj)
    _apply_auto_smooth(obj)
    return obj


def op_curve_sweep(spec: dict[str, Any], coll) -> bpy.types.Object:
    """Sweep a continuously varying rectangular or custom 2D profile along a 3D spine."""
    name = str(spec["name"])
    spine_pts = spec["spine"]
    steps = max(4, int(spec.get("steps", 24)))
    spine = _resample_ring(spine_pts, steps, closed=False)

    w0, w1 = float(spec.get("width_start", 8.0)), float(spec.get("width_end", spec.get("width_start", 8.0)))
    h0, h1 = float(spec.get("height_start", 4.5)), float(spec.get("height_end", spec.get("height_start", 4.5)))
    roll0 = math.radians(float(spec.get("roll_start_deg", 0.0)))
    roll1 = math.radians(float(spec.get("roll_end_deg", 0.0)))
    profile_2d = spec.get("profile_2d")  # normalized [-0.5..0.5] x [0..1] if provided

    if not profile_2d:
        profile_2d = [[-0.5, 0.0], [0.5, 0.0], [0.5, 1.0], [-0.5, 1.0]]
    prof = np.asarray(profile_2d, dtype=np.float64)

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    rings = []
    up = np.array([0.0, 0.0, 1.0])

    for k in range(steps):
        t = k / (steps - 1)
        if k == 0:
            tangent = spine[1] - spine[0]
        elif k == steps - 1:
            tangent = spine[-1] - spine[-2]
        else:
            tangent = spine[k + 1] - spine[k - 1]
        t_len = float(np.linalg.norm(tangent))
        tangent = tangent / t_len if t_len > 1e-9 else np.array([1.0, 0.0, 0.0])

        right = np.cross(tangent, up)
        r_len = float(np.linalg.norm(right))
        if r_len < 1e-6:
            right = np.array([0.0, 1.0, 0.0])
        else:
            right /= r_len
        local_up = np.cross(right, tangent)
        local_up /= max(float(np.linalg.norm(local_up)), 1e-9)

        roll = roll0 + (roll1 - roll0) * t
        cr, sr = math.cos(roll), math.sin(roll)
        r_rot = right * cr + local_up * sr
        u_rot = -right * sr + local_up * cr

        w = w0 + (w1 - w0) * t
        h = h0 + (h1 - h0) * t
        ring = [
            bm.verts.new(tuple(spine[k] + r_rot * (px * w) + u_rot * (py * h)))
            for px, py in prof
        ]
        rings.append(ring)

    n = len(prof)
    for k in range(steps - 1):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]))
    if spec.get("cap_ends", True):
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    _tag_ground_vg(obj)
    _apply_auto_smooth(obj)
    return obj


def op_freeform_roof(spec: dict[str, Any], coll, ctrl_coll) -> bpy.types.Object:
    """Build a parametric freeform roof with optional ground-contact blend and Lattice stack."""
    name = str(spec["name"])
    span_x = float(spec.get("span_x", 36.0))
    span_y = float(spec.get("span_y", 22.0))
    origin = spec.get("origin", [0.0, 0.0, 0.0])
    nx = max(4, int(spec.get("nx", 16)))
    ny = max(4, int(spec.get("ny", 10)))
    start_z = float(spec.get("start_z", 0.0))
    end_z = float(spec.get("end_z", 7.5))
    arch_z = float(spec.get("arch_z", 1.5))
    wave_z = float(spec.get("wave_z", 0.0))
    wave_cycles = float(spec.get("wave_cycles", 1.0))
    power = float(spec.get("rise_power", 1.5))

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    grid = []
    ox, oy, oz = float(origin[0]), float(origin[1]), float(origin[2])
    for ix in range(nx + 1):
        u = ix / nx
        x = ox + u * span_x
        row = []
        for iy in range(ny + 1):
            v = (iy / ny) - 0.5
            y = oy + v * span_y
            z_base = start_z + (end_z - start_z) * (u ** power)
            z_arch = arch_z * math.sin(math.pi * u) * (1.0 - 4.0 * v * v)
            z_wave = wave_z * math.sin(2.0 * math.pi * wave_cycles * v) * math.sin(math.pi * u)
            row.append(bm.verts.new((x, y, oz + z_base + z_arch + z_wave)))
        grid.append(row)

    for ix in range(nx):
        for iy in range(ny):
            bm.faces.new((grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)

    vg_fixed = obj.vertex_groups.new(name="VG_FIXED_GROUND")
    vg_fixed.lock_weight = True
    vg_cant = obj.vertex_groups.new(name="VG_CANTILEVER_ZONE")
    for vert in mesh.vertices:
        u_est = (vert.co.x - ox) / max(span_x, 1e-6)
        if u_est <= 1.0 / nx + 1e-6:
            vg_fixed.add([vert.index], 1.0, "REPLACE")
        elif u_est >= 0.65:
            vg_cant.add([vert.index], min(1.0, (u_est - 0.65) / 0.35), "REPLACE")

    if spec.get("with_lattice", True):
        lat_data = bpy.data.lattices.new(f"CTRL-{name}_Lattice")
        lat_data.points_u, lat_data.points_v, lat_data.points_w = 4, 3, 2
        lat_data.interpolation_type_u = "KEY_BSPLINE"
        lat_data.interpolation_type_v = "KEY_BSPLINE"
        lat_obj = bpy.data.objects.new(f"CTRL-{name}_Lattice", lat_data)
        ctrl_coll.objects.link(lat_obj)
        bbox = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        xs, ys, zs = [p.x for p in bbox], [p.y for p in bbox], [p.z for p in bbox]
        lat_obj.location = (0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs)))
        lat_obj.scale = (max(xs) - min(xs) + 0.5, max(ys) - min(ys) + 0.5, max(max(zs) - min(zs), 1.0) + 0.5)
        lift = float(spec.get("cantilever_lift_m", 0.0))
        if abs(lift) > 1e-6:
            for idx, pt in enumerate(lat_data.points):
                if idx % lat_data.points_u == lat_data.points_u - 1:
                    pt.co_deform.z += lift / lat_obj.scale.z
        mod_lat = obj.modifiers.new("Lattice_Control", "LATTICE")
        mod_lat.object = lat_obj
        mod_lat.vertex_group = "VG_CANTILEVER_ZONE"

    if spec.get("subsurf_levels", 2) > 0:
        mod_sub = obj.modifiers.new("SubSurf", "SUBSURF")
        mod_sub.levels = int(spec.get("subsurf_levels", 2))
        mod_sub.render_levels = int(spec.get("subsurf_render_levels", 3))
    if spec.get("thickness_m", 0.35) > 0.0:
        mod_sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        mod_sol.thickness = float(spec.get("thickness_m", 0.35))
        mod_sol.offset = float(spec.get("solidify_offset", -1.0))

    _apply_auto_smooth(obj)
    return obj


def op_earth_sheltered(spec: dict[str, Any], coll) -> bpy.types.Object:
    """Create a landscape/earth-sheltered shell rising smoothly from ground grade."""
    name = str(spec["name"])
    width = float(spec.get("width_x", 60.0))
    depth = float(spec.get("depth_y", 40.0))
    nx = max(8, int(spec.get("nx", 28)))
    ny = max(8, int(spec.get("ny", 20)))
    mounds = spec.get("mounds", [{"center": [0.0, 0.0], "radius_x": 16.0, "radius_y": 11.0, "height": 6.5}])
    origin = spec.get("origin", [0.0, 0.0, 0.0])
    ox, oy, oz = float(origin[0]), float(origin[1]), float(origin[2])

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm = bmesh.new()
    grid = []
    for ix in range(nx + 1):
        x = ox + (ix / nx - 0.5) * width
        row = []
        for iy in range(ny + 1):
            y = oy + (iy / ny - 0.5) * depth
            z = oz
            for m in mounds:
                cx, cy = float(m["center"][0]), float(m["center"][1])
                rx = max(float(m.get("radius_x", 10.0)), 1e-3)
                ry = max(float(m.get("radius_y", rx)), 1e-3)
                h = float(m.get("height", 5.0))
                r2 = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if r2 < 1.0:
                    # C1 smooth cosine bell blending seamlessly to z=oz at boundary
                    z += h * 0.5 * (1.0 + math.cos(math.pi * math.sqrt(r2)))
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for ix in range(nx):
        for iy in range(ny):
            bm.faces.new((grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    _tag_ground_vg(obj, z_tol=oz + 0.05)
    if spec.get("thickness_m", 0.0) > 0.0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = float(spec["thickness_m"])
        sol.offset = -1.0
    _apply_auto_smooth(obj)
    return obj


def op_boolean(spec: dict[str, Any], cut_coll) -> bpy.types.Object:
    """Non-destructive boolean cut (atrium/courtyard/opening) or multi-mass union."""
    target = bpy.data.objects.get(spec["target"])
    if target is None or target.type != "MESH":
        raise ValueError(f"Boolean target {spec['target']!r} not found")
    operation = str(spec.get("operation", "DIFFERENCE")).upper()
    if operation not in {"DIFFERENCE", "UNION", "INTERSECT"}:
        raise ValueError("operation must be DIFFERENCE, UNION, or INTERSECT")

    cutter_name = spec.get("cutter")
    if cutter_name and bpy.data.objects.get(cutter_name):
        cutter = bpy.data.objects[cutter_name]
    elif "cutter_box" in spec:
        box = spec["cutter_box"]
        c_name = cutter_name or f"CUT-{target.name}_{len(target.modifiers)}"
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        mesh = bpy.data.meshes.new(f"{c_name}_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        cutter = bpy.data.objects.new(c_name, mesh)
        cutter.location = tuple(box["center"])
        cutter.scale = tuple(box["size"])
        if "rotation_deg" in box:
            cutter.rotation_euler = tuple(math.radians(a) for a in box["rotation_deg"])
        cut_coll.objects.link(cutter)
    else:
        raise ValueError("Provide existing cutter name or cutter_box {center, size}")

    if operation == "DIFFERENCE":
        cutter.hide_render = True
        cutter.display_type = "WIRE"

    mod = target.modifiers.new(spec.get("modifier_name", f"Bool_{operation}"), "BOOLEAN")
    mod.operation = operation
    mod.object = cutter
    mod.solver = str(spec.get("solver", "EXACT")).upper()
    return target


def op_deform_mass(spec: dict[str, Any]) -> bpy.types.Object:
    """Apply architectural bend, twist, taper, or local boundary smoothing."""
    target = bpy.data.objects.get(spec["target"])
    if target is None or target.type != "MESH":
        raise ValueError(f"Deform target {spec['target']!r} not found")
    mode = str(spec["mode"]).upper()
    if mode in {"BEND", "TWIST", "TAPER"}:
        mod = target.modifiers.new(spec.get("modifier_name", f"Deform_{mode}"), "SIMPLE_DEFORM")
        mod.deform_method = mode
        mod.deform_axis = str(spec.get("axis", "Z")).upper()
        if mode in {"BEND", "TWIST"}:
            mod.angle = math.radians(float(spec.get("angle_deg", 15.0)))
        else:
            mod.factor = float(spec.get("factor", 0.2))
        if spec.get("vertex_group"):
            mod.vertex_group = str(spec["vertex_group"])
    elif mode == "BOUNDARY_SMOOTH":
        mod = target.modifiers.new(spec.get("modifier_name", "Boundary_Smooth"), "SMOOTH")
        mod.factor = float(spec.get("factor", 0.5))
        mod.iterations = int(spec.get("iterations", 4))
        if spec.get("vertex_group"):
            mod.vertex_group = str(spec["vertex_group"])
    else:
        raise ValueError("Deform mode must be BEND, TWIST, TAPER, or BOUNDARY_SMOOTH")
    return target


def op_control_mesh(spec: dict[str, Any], coll) -> bpy.types.Object:
    """Create a low-poly architectural control cage with optional SubSurf and edge creases."""
    name = str(spec["name"])
    verts = spec["vertices"]
    faces = spec["faces"]
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    creases = spec.get("edge_creases", {})
    if creases:
        attr = mesh.attributes.get("crease_edge") or mesh.attributes.new("crease_edge", "FLOAT", "EDGE")
        vals = [0.0] * len(mesh.edges)
        for edge_idx, weight in creases.items():
            idx = int(edge_idx)
            if 0 <= idx < len(vals):
                vals[idx] = float(weight)
        attr.data.foreach_set("value", vals)

    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    if spec.get("subsurf_levels", 2) > 0:
        mod = obj.modifiers.new("SubSurf", "SUBSURF")
        mod.levels = int(spec.get("subsurf_levels", 2))
        mod.render_levels = int(spec.get("subsurf_render_levels", 3))
    _tag_ground_vg(obj)
    _apply_auto_smooth(obj)
    return obj


def summarize_object(obj) -> dict[str, Any]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(depsgraph)
    mesh = ev.to_mesh()
    try:
        pts = [ev.matrix_world @ v.co for v in mesh.vertices]
        if pts:
            xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
            bbox = {
                "x": [round(min(xs), 3), round(max(xs), 3)],
                "y": [round(min(ys), 3), round(max(ys), 3)],
                "z": [round(min(zs), 3), round(max(zs), 3)],
            }
        else:
            bbox = {}
        return {
            "name": obj.name,
            "vertices": len(mesh.vertices),
            "faces": len(mesh.polygons),
            "modifiers": [m.name for m in obj.modifiers],
            "bbox_m": bbox,
        }
    finally:
        ev.to_mesh_clear()


def run_batch(config: dict[str, Any], input_blend: Path | None, output_blend: Path) -> dict[str, Any]:
    if input_blend is not None:
        bpy.ops.wm.open_mainfile(filepath=str(input_blend), load_ui=False, use_scripts=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    shell_coll = ensure_collection(config.get("collection", "Hero_Shell"))
    ctrl_coll = ensure_collection("Master_Controls")
    ctrl_coll.hide_render = True
    cut_coll = ensure_collection("Cutters")
    cut_coll.hide_render = True

    touched: list[bpy.types.Object] = []
    for spec in config.get("operations", []):
        op = str(spec["op"]).lower()
        target_coll = ensure_collection(spec["collection"]) if spec.get("collection") else shell_coll
        if op == "non_ortho_extrude":
            obj = op_non_ortho_extrude(spec, target_coll)
        elif op == "multi_section_loft":
            obj = op_multi_section_loft(spec, target_coll)
        elif op == "curve_sweep":
            obj = op_curve_sweep(spec, target_coll)
        elif op == "freeform_roof":
            obj = op_freeform_roof(spec, target_coll, ctrl_coll)
        elif op == "earth_sheltered":
            obj = op_earth_sheltered(spec, target_coll)
        elif op == "boolean":
            obj = op_boolean(spec, cut_coll)
        elif op == "deform":
            obj = op_deform_mass(spec)
        elif op == "control_mesh":
            obj = op_control_mesh(spec, target_coll)
        else:
            raise ValueError(f"Unsupported massing operation: {op!r}")
        if obj not in touched:
            touched.append(obj)

    bpy.context.view_layer.update()
    summaries = [summarize_object(o) for o in touched]
    if bpy.ops.wm.save_as_mainfile(filepath=str(output_blend)) != {"FINISHED"} or not output_blend.is_file():
        raise RuntimeError(f"Could not save Blender file: {output_blend}")
    return {
        "blender_version": bpy.app.version_string,
        "output_blend": str(output_blend),
        "objects": summaries,
    }


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ops_json", type=Path, help="JSON file describing combinable massing operations")
    parser.add_argument("output", type=Path, help="Output .blend path")
    parser.add_argument("--input", type=Path, default=None, help="Optional existing .blend to append/modify")
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if output.suffix.lower() != ".blend" or not output.parent.is_dir():
        raise ValueError("Output must be a .blend path in an existing directory")
    config = json.loads(args.ops_json.read_text(encoding="utf-8-sig"))
    result = run_batch(config, args.input.resolve() if args.input else None, output)
    print("@@JSON@@" + json.dumps(result, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
