"""Reference-image-driven architectural modeling and 2D-to-3D local editing in Blender.

MIT License (clean-room implementation for ArchDesign-skill).
Supports:
  - place-refs: place orthographic/perspective reference images in Reference_Planes
  - silhouette-mass: synthesize editable 3D roof/mass grid from front+side silhouettes
  - sketch-edit: project 2D image/sketch coordinates via camera rays onto 3D mesh and sculpt
  - compare: compare silhouettes and dual-baseline visual diffs (works without Blender)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_edit_core as ref_core
import sculpt_core
import visual_effect_check as vec


def _load_rgb(path: Path) -> np.ndarray:
    from PIL import Image

    with Image.open(path) as img:
        return np.array(img.convert("RGB"))


def cmd_compare(args) -> dict[str, Any]:
    ref_img = _load_rgb(args.reference)
    cand_img = _load_rgb(args.candidate)
    if ref_img.shape != cand_img.shape:
        from PIL import Image

        with Image.open(args.candidate) as img:
            cand_img = np.array(img.convert("RGB").resize((ref_img.shape[1], ref_img.shape[0])))
    ref_mask = ref_core.extract_silhouette_mask(ref_img, threshold=args.threshold)
    cand_mask = ref_core.extract_silhouette_mask(cand_img, threshold=args.threshold)
    report: dict[str, Any] = {"silhouette": ref_core.compare_silhouettes(ref_mask, cand_mask)}

    if args.baseline_b and args.roi:
        from PIL import Image

        b_img = _load_rgb(args.baseline_b)
        with Image.open(args.roi) as r_img:
            roi_mask = np.array(r_img.convert("L"))
        ve = vec.evaluate_visual_effect(ref_img, b_img, cand_img, roi_mask, expected_level=args.level)
        ve.pop("delta_map", None)
        report["dual_baseline"] = ve
    return report


def _ensure_collection(bpy, name: str):
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if coll.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(coll)
    return coll


def cmd_place_refs(args) -> dict[str, Any]:
    import bpy

    if args.input:
        bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    spec = json.loads(args.config.read_text(encoding="utf-8-sig"))
    coll = _ensure_collection(bpy, "Reference_Planes")
    coll.hide_render = True
    rotations = {
        "front": (math.pi / 2.0, 0.0, 0.0),
        "back": (math.pi / 2.0, 0.0, math.pi),
        "side": (math.pi / 2.0, 0.0, math.pi / 2.0),
        "top": (0.0, 0.0, 0.0),
    }
    placed = []
    for item in spec.get("references", []):
        img_path = Path(item["image"]).resolve()
        if not img_path.is_file():
            raise FileNotFoundError(f"Reference image not found: {img_path}")
        view = str(item.get("view", "front")).lower()
        name = item.get("name", f"REF_{view.upper()}")
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = "IMAGE"
        empty.data = bpy.data.images.load(str(img_path), check_existing=True)
        empty.empty_display_size = float(item.get("width_m", 30.0))
        empty.location = tuple(item.get("location", [0.0, 0.0, 0.0]))
        if "rotation_deg" in item:
            empty.rotation_euler = tuple(math.radians(a) for a in item["rotation_deg"])
        else:
            empty.rotation_euler = rotations.get(view, (math.pi / 2.0, 0.0, 0.0))
        empty.use_empty_image_alpha = True
        empty.color[3] = float(item.get("opacity", 0.45))
        empty.hide_render = True
        coll.objects.link(empty)
        placed.append(name)

    out = args.output.resolve()
    if bpy.ops.wm.save_as_mainfile(filepath=str(out)) != {"FINISHED"}:
        raise RuntimeError(f"Could not save {out}")
    return {"blender_version": bpy.app.version_string, "output_blend": str(out), "placed": placed}


def cmd_silhouette_mass(args) -> dict[str, Any]:
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    front_mask = ref_core.extract_silhouette_mask(_load_rgb(args.front), threshold=args.threshold)
    side_mask = ref_core.extract_silhouette_mask(_load_rgb(args.side), threshold=args.threshold)
    verts, faces = ref_core.silhouette_profiles_to_roof_grid(
        front_mask, side_mask, args.span_x, args.span_y, args.max_height, nx=args.nx, ny=args.ny
    )

    coll = _ensure_collection(bpy, "Hero_Shell")
    mesh = bpy.data.meshes.new(f"{args.name}_Mesh")
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(args.name, mesh)
    coll.objects.link(obj)

    vg = obj.vertex_groups.new(name="VG_FIXED_GROUND")
    vg.lock_weight = True
    ground_ids = [i for i, v in enumerate(verts) if v[2] <= 0.15]
    if ground_ids:
        vg.add(ground_ids, 1.0, "REPLACE")

    if args.subsurf > 0:
        sub = obj.modifiers.new("SubSurf", "SUBSURF")
        sub.levels = args.subsurf
        sub.render_levels = args.subsurf + 1
    if args.thickness > 0:
        sol = obj.modifiers.new("Solidify", "SOLIDIFY")
        sol.thickness = args.thickness
        sol.offset = -1.0

    out = args.output.resolve()
    if bpy.ops.wm.save_as_mainfile(filepath=str(out)) != {"FINISHED"}:
        raise RuntimeError(f"Could not save {out}")
    return {
        "blender_version": bpy.app.version_string,
        "output_blend": str(out),
        "object": obj.name,
        "vertices": len(verts),
        "faces": len(faces),
        "ground_anchored_vertices": len(ground_ids),
    }


def cmd_sketch_edit(args) -> dict[str, Any]:
    import bpy
    import blender_sculpt

    bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
    spec = json.loads(args.config.read_text(encoding="utf-8-sig"))
    obj_name = spec.get("object", args.object)
    obj = bpy.context.scene.objects.get(obj_name)
    if obj is None or obj.type != "MESH":
        raise ValueError(f"Target mesh {obj_name!r} not found")

    cam = spec["camera"]
    eye = cam["eye"]
    aim = cam["aim"]
    fov_x = float(cam.get("fov_x_deg", 49.134))
    aspect = float(cam.get("aspect", 16.0 / 9.0))

    world_verts, faces = blender_sculpt._extract_world_mesh(obj)
    sculpt_ops: list[dict[str, Any]] = []
    projected_hits: list[dict[str, Any]] = []

    for edit in spec.get("sketch_edits", []):
        op = str(edit.get("op", "draw")).lower()
        if "uv_points" in edit:
            pts_3d = []
            for uv in edit["uv_points"]:
                ro, rd = ref_core.camera_uv_to_world_ray(uv[0], uv[1], eye, aim, fov_x, aspect)
                hit = sculpt_core.raycast_mesh(world_verts, faces, ro, rd)
                if hit is not None:
                    pts_3d.append(hit["point"].tolist())
            if len(pts_3d) < 2:
                raise ValueError("Fewer than 2 sketch stroke points hit the target mesh")
            projected_hits.append({"op": "stroke", "hits": len(pts_3d)})
            sculpt_ops.append({
                "op": "stroke",
                "brush": edit.get("brush", "draw"),
                "points": pts_3d,
                "radius": float(edit.get("radius", 3.0)),
                "depth_m": float(edit.get("depth_m", 0.8)),
                "direction": edit.get("direction"),
                "falloff": edit.get("falloff", "smooth"),
            })
        else:
            uv = edit["uv"]
            ro, rd = ref_core.camera_uv_to_world_ray(uv[0], uv[1], eye, aim, fov_x, aspect)
            hit = sculpt_core.raycast_mesh(world_verts, faces, ro, rd)
            if hit is None:
                raise ValueError(f"Camera ray for uv={uv} missed target mesh {obj.name!r}")
            pt = hit["point"].tolist()
            projected_hits.append({"op": op, "uv": uv, "hit_point_m": [round(x, 3) for x in pt]})
            entry = {k: v for k, v in edit.items() if k != "uv"}
            entry["op"] = op
            entry["center"] = pt
            sculpt_ops.append(entry)

    summary = blender_sculpt.apply_headless_sculpt(
        obj,
        sculpt_ops,
        fixed_vgs=spec.get("fixed_vertex_groups", ["VG_FIXED_GROUND"]),
        shape_key_name=spec.get("shape_key", "Edit_Sketch_Projected"),
        in_place=bool(spec.get("in_place", False)),
        preview=bool(args.preview or spec.get("preview", False)),
    )
    out = args.output.resolve()
    if bpy.ops.wm.save_as_mainfile(filepath=str(out)) != {"FINISHED"}:
        raise RuntimeError(f"Could not save {out}")
    return {
        "blender_version": bpy.app.version_string,
        "output_blend": str(out),
        "projected_hits": projected_hits,
        **summary,
    }


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_ref = sub.add_parser("place-refs", help="place reference image planes in Blender")
    p_ref.add_argument("config", type=Path)
    p_ref.add_argument("output", type=Path)
    p_ref.add_argument("--input", type=Path, default=None)

    p_sil = sub.add_parser("silhouette-mass", help="generate editable roof/mass mesh from front+side silhouettes")
    p_sil.add_argument("front", type=Path)
    p_sil.add_argument("side", type=Path)
    p_sil.add_argument("output", type=Path)
    p_sil.add_argument("--name", default="GEO-Ref_Mass")
    p_sil.add_argument("--span-x", type=float, default=36.0)
    p_sil.add_argument("--span-y", type=float, default=22.0)
    p_sil.add_argument("--max-height", type=float, default=9.0)
    p_sil.add_argument("--nx", type=int, default=16)
    p_sil.add_argument("--ny", type=int, default=10)
    p_sil.add_argument("--subsurf", type=int, default=2)
    p_sil.add_argument("--thickness", type=float, default=0.35)
    p_sil.add_argument("--threshold", type=float, default=18.0)

    p_sk = sub.add_parser("sketch-edit", help="project 2D sketch annotations to 3D mesh and apply local sculpt")
    p_sk.add_argument("input", type=Path)
    p_sk.add_argument("config", type=Path)
    p_sk.add_argument("output", type=Path)
    p_sk.add_argument("--object", default="GEO-Roof_Master")
    p_sk.add_argument("--preview", action="store_true")

    p_cmp = sub.add_parser("compare", help="compare reference and candidate renders offline (no Blender needed)")
    p_cmp.add_argument("reference", type=Path)
    p_cmp.add_argument("candidate", type=Path)
    p_cmp.add_argument("--threshold", type=float, default=18.0)
    p_cmp.add_argument("--baseline-b", type=Path, default=None)
    p_cmp.add_argument("--roi", type=Path, default=None)
    p_cmp.add_argument("--level", choices=("subtle", "medium", "strong"), default="medium")

    args = parser.parse_args(argv)
    if args.command == "compare":
        res = cmd_compare(args)
    elif args.command == "place-refs":
        res = cmd_place_refs(args)
    elif args.command == "silhouette-mass":
        res = cmd_silhouette_mass(args)
    else:
        res = cmd_sketch_edit(args)
    print("@@JSON@@" + json.dumps(res, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
