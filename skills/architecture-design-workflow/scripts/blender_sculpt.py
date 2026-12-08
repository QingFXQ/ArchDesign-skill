"""Blender architectural sculpting wrapper (headless NumPy batch + optional GUI helper).

MIT License (clean-room implementation for ArchDesign-skill).
Headless mode (--background) uses sculpt_core.py via NumPy and writes edits to a
non-destructive relative Shape Key (preserving VG_FIXED_GROUND anchors).
Optional GUI helper invokes native bpy.ops.sculpt.brush_stroke in live sessions only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sculpt_core


def ensure_collection(name: str, parent=None):
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    root = parent or bpy.context.scene.collection
    if coll.name not in root.children:
        root.children.link(coll)
    return coll


def _extract_world_mesh(obj: bpy.types.Object) -> tuple[np.ndarray, list[tuple[int, ...]]]:
    mesh = obj.data
    n = len(mesh.vertices)
    flat = np.empty(n * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", flat)
    local = flat.reshape((n, 3))
    mat = np.asarray(obj.matrix_world, dtype=np.float64)
    world = (local @ mat[:3, :3].T) + mat[:3, 3]
    faces = [tuple(poly.vertices) for poly in mesh.polygons]
    return world, faces


def _world_to_local(obj: bpy.types.Object, world_verts: np.ndarray) -> np.ndarray:
    inv = np.asarray(obj.matrix_world.inverted(), dtype=np.float64)
    return (world_verts @ inv[:3, :3].T) + inv[:3, 3]


def _build_vg_mask(obj: bpy.types.Object, fixed_vg_names: list[str]) -> np.ndarray:
    n = len(obj.data.vertices)
    mask = np.zeros(n, dtype=np.float64)
    group_indices = {
        vg.index for name in fixed_vg_names
        if (vg := obj.vertex_groups.get(name)) is not None
    }
    if not group_indices:
        return mask
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in group_indices and g.weight > mask[v.index]:
                mask[v.index] = min(1.0, float(g.weight))
    return mask


def _make_diff_preview(obj: bpy.types.Object, disp_m: np.ndarray, threshold_m: float = 0.005) -> str | None:
    """Create a single-mesh preview highlighting sculpted faces (additive green)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(ev, depsgraph=depsgraph)
    if len(mesh.vertices) == len(disp_m):
        marked = [poly for poly in mesh.polygons if any(disp_m[i] > threshold_m for i in poly.vertices)]
    else:
        marked = list(mesh.polygons) if float(disp_m.max()) > threshold_m else []
    if not marked:
        bpy.data.meshes.remove(mesh)
        return None

    mat_name = "MAT_Sculpt_Diff"
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    color = (0.045, 0.52, 0.15, 1.0)
    mat.diffuse_color = color
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = 0.6
    if not mesh.materials:
        base_mat = bpy.data.materials.get("MAT_Diff_Base") or bpy.data.materials.new("MAT_Diff_Base")
        mesh.materials.append(base_mat)
    mesh.materials.append(mat)
    slot_idx = len(mesh.materials) - 1
    for poly in marked:
        poly.material_index = slot_idx

    preview = bpy.data.objects.new(f"PREVIEW_{obj.name}", mesh)
    ensure_collection("Edit_Preview").objects.link(preview)
    preview.matrix_world = ev.matrix_world.copy()
    preview["sculpt_source"] = obj.name
    obj.hide_render = True
    obj.hide_set(True)
    return preview.name


def apply_headless_sculpt(
    obj: bpy.types.Object,
    ops: list[dict[str, Any]],
    fixed_vgs: list[str] | None = None,
    shape_key_name: str | None = "Edit_Sculpt",
    in_place: bool = False,
    preview: bool = False,
) -> dict[str, Any]:
    """Run batch NumPy architectural sculpting on a Blender mesh object."""
    if obj.type != "MESH":
        raise ValueError(f"Object {obj.name!r} is not a MESH")
    if obj.data.users > 1:
        obj.data = obj.data.copy()

    world_before, faces = _extract_world_mesh(obj)
    mask = _build_vg_mask(obj, fixed_vgs or ["VG_FIXED_GROUND"])
    world_after, final_mask, summary = sculpt_core.apply_sculpt_ops(world_before, faces, ops, mask=mask)
    local_after = _world_to_local(obj, world_after)
    disp_m = np.linalg.norm(world_after - world_before, axis=1)

    created_key = None
    if in_place:
        obj.data.vertices.foreach_set("co", local_after.astype(np.float32).ravel())
        obj.data.update()
    else:
        if obj.data.shape_keys is None:
            obj.shape_key_add(name="Basis", from_mix=False)
        key = obj.shape_key_add(name=shape_key_name or "Edit_Sculpt", from_mix=False)
        key.relative_key = obj.data.shape_keys.reference_key
        key.slider_min, key.slider_max = 0.0, 1.0
        key.data.foreach_set("co", local_after.astype(np.float32).ravel())
        key.value = 1.0
        created_key = key.name

    bpy.context.view_layer.update()
    preview_name = _make_diff_preview(obj, disp_m) if preview else None
    return {
        "object": obj.name,
        "mode": "in_place" if in_place else "shape_key",
        "shape_key": created_key,
        "preview_object": preview_name,
        **summary,
    }


def apply_gui_sculpt_stroke(
    obj: bpy.types.Object,
    points_3d: list[list[float]],
    brush_name: str = "Draw",
    radius_px: int = 40,
    strength: float = 0.4,
) -> dict[str, Any]:
    """Interactive live-GUI Sculpt Mode helper (requires live Blender window, NOT --background)."""
    if bpy.app.background:
        raise RuntimeError(
            "apply_gui_sculpt_stroke requires a live Blender GUI session; "
            "use apply_headless_sculpt in --background mode."
        )
    from bpy_extras import view3d_utils

    win = bpy.context.window_manager.windows[0]
    area = next((a for a in win.screen.areas if a.type == "VIEW_3D"), None)
    if area is None:
        raise RuntimeError("No VIEW_3D area found in active Blender window")
    region = next((r for r in area.regions if r.type == "WINDOW"), None)
    rv3d = area.spaces.active.region_3d

    # Refresh viewport projection matrices before 3D->2D stroke projection
    bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
    inv_mat = obj.matrix_world.inverted()

    stroke_items = []
    for idx, pt in enumerate(points_3d):
        co_world = Vector(pt)
        co_2d = view3d_utils.location_3d_to_region_2d(region, rv3d, co_world)
        if co_2d is None:
            continue
        # Blender 5.x sculpt.brush_stroke expects local-space location and no pen_flip key
        co_local = inv_mat @ co_world
        stroke_items.append({
            "name": f"pt_{idx}",
            "location": tuple(co_local),
            "mouse": (float(co_2d.x), float(co_2d.y)),
            "mouse_event": (float(co_2d.x), float(co_2d.y)),
            "pressure": 1.0,
            "size": float(radius_px),
            "x_tilt": 0.0,
            "y_tilt": 0.0,
            "is_start": idx == 0,
            "time": float(idx) * 0.05,
        })
    if not stroke_items:
        raise ValueError("None of the 3D stroke points projected inside the active VIEW_3D viewport")

    with bpy.context.temp_override(window=win, area=area, region=region, active_object=obj, object=obj):
        bpy.ops.object.mode_set(mode="SCULPT")
        sculpt = bpy.context.tool_settings.sculpt
        # Architectural default: disable symmetry axes unless explicitly requested
        sculpt.use_symmetry_x = False
        sculpt.use_symmetry_y = False
        sculpt.use_symmetry_z = False
        if sculpt.brush:
            sculpt.brush.size = int(radius_px)
            sculpt.brush.strength = float(strength)
        bpy.ops.sculpt.brush_stroke(stroke=stroke_items, mode="NORMAL")
        bpy.ops.object.mode_set(mode="OBJECT")

    return {"object": obj.name, "mode": "gui_sculpt", "brush": brush_name, "stroke_points": len(stroke_items)}


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input .blend file")
    parser.add_argument("ops_json", type=Path, help="JSON file with sculpt operations")
    parser.add_argument("output", type=Path, help="Output .blend path")
    parser.add_argument("--object", default="GEO-Roof_Master", help="Target mesh object name")
    parser.add_argument("--fixed-vg", action="append", default=None, help="Frozen vertex group(s)")
    parser.add_argument("--shape-key", default="Edit_Sculpt", help="Name of created relative Shape Key")
    parser.add_argument("--in-place", action="store_true", help="Modify base vertices directly instead of Shape Key")
    parser.add_argument("--preview", action="store_true", help="Generate green diff preview mesh")
    args = parser.parse_args(argv)

    bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
    obj = bpy.context.scene.objects.get(args.object)
    if obj is None or obj.type != "MESH":
        raise ValueError(f"Mesh object {args.object!r} not found")

    payload = json.loads(args.ops_json.read_text(encoding="utf-8-sig"))
    ops = payload["operations"] if isinstance(payload, dict) else payload
    fixed_vgs = args.fixed_vg or (payload.get("fixed_vertex_groups") if isinstance(payload, dict) else None) or ["VG_FIXED_GROUND"]
    summary = apply_headless_sculpt(
        obj, ops, fixed_vgs=fixed_vgs, shape_key_name=args.shape_key,
        in_place=args.in_place, preview=args.preview,
    )
    output = args.output.resolve()
    if bpy.ops.wm.save_as_mainfile(filepath=str(output)) != {"FINISHED"} or not output.is_file():
        raise RuntimeError(f"Could not save Blender file: {output}")
    print("@@JSON@@" + json.dumps({
        "blender_version": bpy.app.version_string,
        "output_blend": str(output),
        **summary,
    }, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
