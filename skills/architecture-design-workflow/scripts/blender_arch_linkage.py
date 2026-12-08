"""Geometry Nodes and modifier-driven architectural form-to-component linkage.

MIT License (clean-room implementation for ArchDesign-skill).
Provides auto-updating roof ribs, diagrid/grid shells, roof-following columns,
curtain-wall mullion/panelization, and clean surface export for SurfaceCraft / PQ solvers.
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
from mathutils import Vector


def ensure_collection(name: str, parent=None):
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    root = parent or bpy.context.scene.collection
    if coll.name not in root.children:
        root.children.link(coll)
    return coll


def _set_gn_input(mod, socket_name: str, value):
    """Set a Geometry Nodes modifier input safely across Blender 4.x and 5.x."""
    if hasattr(mod, "properties") and hasattr(mod.properties, "inputs"):
        inp = getattr(mod.properties.inputs, socket_name, None)
        if inp is not None and hasattr(inp, "value"):
            inp.value = value
            return
    ng = mod.node_group
    if ng and hasattr(ng, "interface"):
        for item in ng.interface.items_tree:
            if getattr(item, "in_out", None) == "INPUT" and item.name == socket_name:
                mod[item.identifier] = value
                return


def add_roof_rib_array(
    roof: bpy.types.Object,
    struct_coll,
    name: str = "STR-Roof_Ribs",
    axis: str = "X",
    spacing_m: float = 4.0,
    rib_width_m: float = 0.30,
    rib_depth_m: float = 0.65,
) -> bpy.types.Object:
    """Tag regular rib lines on roof mesh and sweep auto-updating GN ribs along underside."""
    mesh = roof.data
    attr_name = f"Rib_Lines_{axis.upper()}"
    attr = mesh.attributes.get(attr_name) or mesh.attributes.new(attr_name, "BOOLEAN", "EDGE")

    # Identify edges aligned with chosen axis at approximately spacing_m intervals
    coords = [roof.matrix_world @ v.co for v in mesh.vertices]
    axis_idx = 0 if axis.upper() == "X" else 1
    ortho_idx = 1 - axis_idx
    ortho_vals = [p[ortho_idx] for p in coords]
    min_o, max_o = min(ortho_vals), max(ortho_vals)
    # Pick target ortho slices
    n_ribs = max(2, int(round((max_o - min_o) / max(spacing_m, 0.5))) + 1)
    targets = [min_o + (max_o - min_o) * i / (n_ribs - 1) for i in range(n_ribs)]
    tol = max(0.35, (max_o - min_o) / max(n_ribs * 4, 8))

    flags = []
    for edge in mesh.edges:
        p0, p1 = coords[edge.vertices[0]], coords[edge.vertices[1]]
        same_slice = abs(p0[ortho_idx] - p1[ortho_idx]) < tol * 0.5
        aligned = abs(p0[axis_idx] - p1[axis_idx]) > 1e-4
        near_target = any(abs(0.5 * (p0[ortho_idx] + p1[ortho_idx]) - t) <= tol for t in targets)
        flags.append(bool(same_slice and aligned and near_target))
    attr.data.foreach_set("value", flags)

    outer_vg_name = "VG_RIB_OUTER_SHELL"
    sol = next((m for m in roof.modifiers if m.type == "SOLIDIFY"), None)
    if sol is not None:
        if not sol.shell_vertex_group:
            roof.vertex_groups.new(name=outer_vg_name)
            sol.shell_vertex_group = outer_vg_name
        else:
            outer_vg_name = sol.shell_vertex_group

    rib = bpy.data.objects.new(name, bpy.data.meshes.new(f"{name}_Mesh"))
    struct_coll.objects.link(rib)
    rib.parent = roof

    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.is_modifier = True
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    s_w = ng.interface.new_socket("RibWidth", in_out="INPUT", socket_type="NodeSocketFloat")
    s_w.default_value = rib_width_m
    s_h = ng.interface.new_socket("RibDepth", in_out="INPUT", socket_type="NodeSocketFloat")
    s_h.default_value = rib_depth_m

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_obj = nodes.new("GeometryNodeObjectInfo")
    n_obj.transform_space = "RELATIVE"
    n_obj.inputs["Object"].default_value = roof

    n_attr = nodes.new("GeometryNodeInputNamedAttribute")
    n_attr.data_type = "BOOLEAN"
    n_attr.inputs["Name"].default_value = attr_name

    n_m2c = nodes.new("GeometryNodeMeshToCurve")
    links.new(n_obj.outputs["Geometry"], n_m2c.inputs["Mesh"])

    if sol is not None:
        n_shell = nodes.new("GeometryNodeInputNamedAttribute")
        n_shell.data_type = "FLOAT"
        n_shell.inputs["Name"].default_value = outer_vg_name
        n_not = nodes.new("FunctionNodeBooleanMath")
        n_not.operation = "NOT"
        n_and = nodes.new("FunctionNodeBooleanMath")
        n_and.operation = "AND"
        links.new(n_attr.outputs["Attribute"], n_and.inputs[0])
        links.new(n_shell.outputs["Attribute"], n_not.inputs[0])
        links.new(n_not.outputs["Boolean"], n_and.inputs[1])
        links.new(n_and.outputs["Boolean"], n_m2c.inputs["Selection"])
    else:
        links.new(n_attr.outputs["Attribute"], n_m2c.inputs["Selection"])

    n_norm = nodes.new("GeometryNodeSetCurveNormal")
    n_norm.inputs["Mode"].default_value = "Z Up"
    n_rect = nodes.new("GeometryNodeCurvePrimitiveQuadrilateral")
    n_rect.mode = "RECTANGLE"
    n_c2m = nodes.new("GeometryNodeCurveToMesh")
    n_c2m.inputs["Fill Caps"].default_value = True

    links.new(n_m2c.outputs["Curve"], n_norm.inputs["Curve"])
    links.new(n_in.outputs["RibWidth"], n_rect.inputs["Width"])
    links.new(n_in.outputs["RibDepth"], n_rect.inputs["Height"])
    links.new(n_norm.outputs["Curve"], n_c2m.inputs["Curve"])
    links.new(n_rect.outputs["Curve"], n_c2m.inputs["Profile Curve"])
    links.new(n_c2m.outputs["Mesh"], n_out.inputs["Geometry"])

    mod = rib.modifiers.new("GN_Roof_Ribs", "NODES")
    mod.node_group = ng
    return rib


def add_diagrid_shell(
    source_obj: bpy.types.Object,
    struct_coll,
    name: str = "STR-Diagrid_Shell",
    tube_radius_m: float = 0.12,
    triangulate: bool = True,
    profile_resolution: int = 6,
) -> bpy.types.Object:
    """Create an auto-updating structural grid/diagrid frame driven by source_obj."""
    grid_obj = bpy.data.objects.new(name, bpy.data.meshes.new(f"{name}_Mesh"))
    struct_coll.objects.link(grid_obj)
    grid_obj.parent = source_obj

    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.is_modifier = True
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    s_r = ng.interface.new_socket("TubeRadius", in_out="INPUT", socket_type="NodeSocketFloat")
    s_r.default_value = tube_radius_m

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_obj = nodes.new("GeometryNodeObjectInfo")
    n_obj.transform_space = "RELATIVE"
    n_obj.inputs["Object"].default_value = source_obj

    geo_out = n_obj.outputs["Geometry"]
    if triangulate:
        n_tri = nodes.new("GeometryNodeTriangulate")
        links.new(geo_out, n_tri.inputs["Mesh"])
        geo_out = n_tri.outputs["Mesh"]

    n_m2c = nodes.new("GeometryNodeMeshToCurve")
    n_prof = nodes.new("GeometryNodeCurvePrimitiveCircle")
    n_prof.inputs["Resolution"].default_value = profile_resolution
    n_c2m = nodes.new("GeometryNodeCurveToMesh")
    n_c2m.inputs["Fill Caps"].default_value = True

    links.new(geo_out, n_m2c.inputs["Mesh"])
    links.new(n_in.outputs["TubeRadius"], n_prof.inputs["Radius"])
    links.new(n_m2c.outputs["Curve"], n_c2m.inputs["Curve"])
    links.new(n_prof.outputs["Curve"], n_c2m.inputs["Profile Curve"])
    links.new(n_c2m.outputs["Mesh"], n_out.inputs["Geometry"])

    mod = grid_obj.modifiers.new("GN_Diagrid", "NODES")
    mod.node_group = ng
    return grid_obj


def add_surface_columns(
    roof: bpy.types.Object,
    struct_coll,
    positions_xy: list[list[float]],
    name: str = "STR-Auto_Columns",
    base_z: float = 0.0,
    radius_m: float = 0.25,
    max_height_m: float = 40.0,
) -> bpy.types.Object:
    """Create vertical columns whose heights auto-adjust to roof underside via GN Raycast."""
    mesh = bpy.data.meshes.new(f"{name}_Bases")
    bm = bmesh.new()
    for xy in positions_xy:
        bm.verts.new((float(xy[0]), float(xy[1]), float(base_z)))
    bm.to_mesh(mesh)
    bm.free()

    col_obj = bpy.data.objects.new(name, mesh)
    struct_coll.objects.link(col_obj)

    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.is_modifier = True
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    s_rad = ng.interface.new_socket("ColumnRadius", in_out="INPUT", socket_type="NodeSocketFloat")
    s_rad.default_value = radius_m

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_roof = nodes.new("GeometryNodeObjectInfo")
    n_roof.transform_space = "RELATIVE"
    n_roof.inputs["Object"].default_value = roof

    n_ray = nodes.new("GeometryNodeRaycast")
    n_ray.inputs["Ray Direction"].default_value = (0.0, 0.0, 1.0)
    n_ray.inputs["Ray Length"].default_value = max_height_m

    n_cyl = nodes.new("GeometryNodeMeshCylinder")
    n_cyl.inputs["Vertices"].default_value = 16
    n_cyl.inputs["Depth"].default_value = 1.0

    # Shift unit cylinder so base sits at Z=0 and top at Z=1
    n_shift = nodes.new("GeometryNodeTransform")
    n_shift.inputs["Translation"].default_value = (0.0, 0.0, 0.5)

    n_scale_vec = nodes.new("ShaderNodeCombineXYZ")
    n_scale_vec.inputs["X"].default_value = 1.0
    n_scale_vec.inputs["Y"].default_value = 1.0

    n_inst = nodes.new("GeometryNodeInstanceOnPoints")
    n_real = nodes.new("GeometryNodeRealizeInstances")

    links.new(n_roof.outputs["Geometry"], n_ray.inputs["Target Geometry"])
    links.new(n_in.outputs["ColumnRadius"], n_cyl.inputs["Radius"])
    links.new(n_cyl.outputs["Mesh"], n_shift.inputs["Geometry"])
    links.new(n_ray.outputs["Hit Distance"], n_scale_vec.inputs["Z"])

    links.new(n_in.outputs["Geometry"], n_inst.inputs["Points"])
    links.new(n_ray.outputs["Is Hit"], n_inst.inputs["Selection"])
    links.new(n_shift.outputs["Geometry"], n_inst.inputs["Instance"])
    links.new(n_scale_vec.outputs["Vector"], n_inst.inputs["Scale"])
    links.new(n_inst.outputs["Instances"], n_real.inputs["Geometry"])
    links.new(n_real.outputs["Geometry"], n_out.inputs["Geometry"])

    mod = col_obj.modifiers.new("GN_Auto_Columns", "NODES")
    mod.node_group = ng
    return col_obj


def add_curtain_wall_panels(
    facade_obj: bpy.types.Object,
    facade_coll,
    name: str = "DER-Curtain_Wall",
    mullion_width_m: float = 0.08,
    mullion_depth_m: float = 0.18,
    panel_inset_m: float = 0.04,
) -> bpy.types.Object:
    """Generate auto-updating curtain-wall mullions + split glass panels from facade quads."""
    cw = bpy.data.objects.new(name, bpy.data.meshes.new(f"{name}_Mesh"))
    facade_coll.objects.link(cw)
    cw.parent = facade_obj

    ng = bpy.data.node_groups.new(f"GN_{name}", "GeometryNodeTree")
    ng.is_modifier = True
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    s_mw = ng.interface.new_socket("MullionWidth", in_out="INPUT", socket_type="NodeSocketFloat")
    s_mw.default_value = mullion_width_m
    s_md = ng.interface.new_socket("MullionDepth", in_out="INPUT", socket_type="NodeSocketFloat")
    s_md.default_value = mullion_depth_m

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_obj = nodes.new("GeometryNodeObjectInfo")
    n_obj.transform_space = "RELATIVE"
    n_obj.inputs["Object"].default_value = facade_obj

    # Branch 1: Mullions from edges
    n_m2c = nodes.new("GeometryNodeMeshToCurve")
    n_rect = nodes.new("GeometryNodeCurvePrimitiveQuadrilateral")
    n_rect.mode = "RECTANGLE"
    n_c2m = nodes.new("GeometryNodeCurveToMesh")
    n_c2m.inputs["Fill Caps"].default_value = True
    links.new(n_obj.outputs["Geometry"], n_m2c.inputs["Mesh"])
    links.new(n_in.outputs["MullionWidth"], n_rect.inputs["Width"])
    links.new(n_in.outputs["MullionDepth"], n_rect.inputs["Height"])
    links.new(n_m2c.outputs["Curve"], n_c2m.inputs["Curve"])
    links.new(n_rect.outputs["Curve"], n_c2m.inputs["Profile Curve"])

    # Branch 2: Individual glass panels via Split Edges + Scale Elements
    n_split = nodes.new("GeometryNodeSplitEdges")
    n_scale = nodes.new("GeometryNodeScaleElements")
    n_scale.domain = "FACE"
    n_scale.inputs["Scale"].default_value = max(0.7, 1.0 - panel_inset_m)
    links.new(n_obj.outputs["Geometry"], n_split.inputs["Mesh"])
    links.new(n_split.outputs["Mesh"], n_scale.inputs["Geometry"])

    n_join = nodes.new("GeometryNodeJoinGeometry")
    links.new(n_c2m.outputs["Mesh"], n_join.inputs["Geometry"])
    links.new(n_scale.outputs["Geometry"], n_join.inputs["Geometry"])
    links.new(n_join.outputs["Geometry"], n_out.inputs["Geometry"])

    mod = cw.modifiers.new("GN_CurtainWall", "NODES")
    mod.node_group = ng
    return cw


def export_surface_obj(obj: bpy.types.Object, out_obj: Path, strip_solidify: bool = True) -> dict[str, Any]:
    """Export evaluated single-layer metric surface OBJ ready for SurfaceCraft --auto-quads."""
    disabled = []
    if strip_solidify:
        for mod in obj.modifiers:
            if mod.type == "SOLIDIFY" and mod.show_viewport:
                mod.show_viewport = False
                disabled.append(mod)
    try:
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        ev = obj.evaluated_get(depsgraph)
        mesh = ev.to_mesh()
        try:
            lines = [f"# Exported from ArchDesign-skill ({obj.name}) in metres\n"]
            for v in mesh.vertices:
                p = ev.matrix_world @ v.co
                lines.append(f"v {p.x:.6f} {p.y:.6f} {p.z:.6f}\n")
            for poly in mesh.polygons:
                idxs = " ".join(str(i + 1) for i in poly.vertices)
                lines.append(f"f {idxs}\n")
            out_obj.parent.mkdir(parents=True, exist_ok=True)
            out_obj.write_text("".join(lines), encoding="utf-8")
            return {
                "object": obj.name,
                "export_obj": str(out_obj),
                "vertices": len(mesh.vertices),
                "faces": len(mesh.polygons),
                "stripped_solidify": [m.name for m in disabled],
            }
        finally:
            ev.to_mesh_clear()
    finally:
        for mod in disabled:
            mod.show_viewport = True


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input .blend file")
    parser.add_argument("config", type=Path, help="JSON linkage specification")
    parser.add_argument("output", type=Path, help="Output .blend path")
    args = parser.parse_args(argv)

    bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
    spec_root = json.loads(args.config.read_text(encoding="utf-8-sig"))
    struct_coll = ensure_collection("Derived_Structure")
    facade_coll = ensure_collection("Derived_Facade")

    created = []
    exports = []
    for item in spec_root.get("linkages", []):
        kind = str(item["type"]).lower()
        src = bpy.data.objects.get(item["source"])
        if src is None or src.type != "MESH":
            raise ValueError(f"Source mesh {item['source']!r} not found")
        if kind == "roof_ribs":
            obj = add_roof_rib_array(
                src, struct_coll,
                name=item.get("name", "STR-Roof_Ribs"),
                axis=item.get("axis", "X"),
                spacing_m=float(item.get("spacing_m", 4.0)),
                rib_width_m=float(item.get("rib_width_m", 0.30)),
                rib_depth_m=float(item.get("rib_depth_m", 0.65)),
            )
            created.append(obj.name)
        elif kind == "diagrid":
            obj = add_diagrid_shell(
                src, struct_coll,
                name=item.get("name", "STR-Diagrid_Shell"),
                tube_radius_m=float(item.get("tube_radius_m", 0.12)),
                triangulate=bool(item.get("triangulate", True)),
            )
            created.append(obj.name)
        elif kind == "surface_columns":
            obj = add_surface_columns(
                src, struct_coll,
                positions_xy=item["positions_xy"],
                name=item.get("name", "STR-Auto_Columns"),
                base_z=float(item.get("base_z", 0.0)),
                radius_m=float(item.get("radius_m", 0.25)),
            )
            created.append(obj.name)
        elif kind == "curtain_wall":
            obj = add_curtain_wall_panels(
                src, facade_coll,
                name=item.get("name", "DER-Curtain_Wall"),
                mullion_width_m=float(item.get("mullion_width_m", 0.08)),
                mullion_depth_m=float(item.get("mullion_depth_m", 0.18)),
            )
            created.append(obj.name)
        elif kind == "export_surface_obj":
            out_path = Path(item["output_obj"]).resolve()
            exports.append(export_surface_obj(src, out_path, strip_solidify=bool(item.get("strip_solidify", True))))
        else:
            raise ValueError(f"Unsupported linkage type: {kind!r}")

    output = args.output.resolve()
    if bpy.ops.wm.save_as_mainfile(filepath=str(output)) != {"FINISHED"} or not output.is_file():
        raise RuntimeError(f"Could not save Blender file: {output}")
    print("@@JSON@@" + json.dumps({
        "blender_version": bpy.app.version_string,
        "output_blend": str(output),
        "created_components": created,
        "exports": exports,
    }, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
