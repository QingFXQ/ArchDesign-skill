"""Build an editable architectural roof and preview bounded local edits in Blender.

Adapted from the supplied ArchDesign examples. Run inside Blender with --python.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


def ensure_collection(name: str, parent=None):
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    root = parent or bpy.context.scene.collection
    if coll.name not in root.children:
        root.children.link(coll)
    return coll


def build_lofted_roof(coll, nx: int = 12, ny: int = 8, span_x: float = 30.0, span_y: float = 18.0):
    """Build a continuous ground-rising-to-cantilever roof mesh from parametric sections."""
    mesh = bpy.data.meshes.new("GEO-Roof_Master_Mesh")
    bm = bmesh.new()
    grid = []
    for ix in range(nx + 1):
        u = ix / nx  # 0 = land/ground contact, 1 = lake cantilever tip
        x = u * span_x
        row = []
        for iy in range(ny + 1):
            v = (iy / ny) - 0.5  # -0.5 .. +0.5
            y = v * span_y
            # Continuous ground rise (z=0 at u=0) to 7.2 m cantilever with subtle transverse arch
            z_spine = 7.2 * (u ** 1.65)
            z_arch = 1.4 * math.sin(math.pi * u) * (1.0 - 4.0 * v * v)
            row.append(bm.verts.new((x, y, z_spine + z_arch)))
        grid.append(row)

    for ix in range(nx):
        for iy in range(ny):
            bm.faces.new((grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("GEO-Roof_Master", mesh)
    coll.objects.link(obj)

    # Mark ground-contact vertices (u == 0) in a locked Vertex Group
    vg_fixed = obj.vertex_groups.new(name="VG_FIXED_GROUND")
    vg_fixed.lock_weight = True
    vg_cantilever = obj.vertex_groups.new(name="VG_CANTILEVER_ZONE")
    for vert in mesh.vertices:
        if vert.co.x <= span_x / 12 + 1e-6:
            vg_fixed.add([vert.index], 1.0, "REPLACE")
        elif vert.co.x >= span_x * 0.65:
            weight = min(1.0, (vert.co.x - span_x * 0.65) / (span_x * 0.35))
            vg_cantilever.add([vert.index], weight, "REPLACE")

    return obj


def attach_lattice_and_stack(roof_obj, ctrl_coll, cantilever_lift_m: float = 1.2):
    """Attach Lattice BEFORE Subdivision Surface + Solidify (non-destructive stack)."""
    lat_data = bpy.data.lattices.new("CTRL-Roof_Lattice")
    lat_data.points_u, lat_data.points_v, lat_data.points_w = 4, 3, 2
    lat_data.interpolation_type_u = "KEY_BSPLINE"
    lat_data.interpolation_type_v = "KEY_BSPLINE"
    lat_obj = bpy.data.objects.new("CTRL-Roof_Lattice", lat_data)
    ctrl_coll.objects.link(lat_obj)

    # Fit lattice to roof bounding box
    bbox = [roof_obj.matrix_world @ Vector(c) for c in roof_obj.bound_box]
    xs = [p.x for p in bbox]
    ys = [p.y for p in bbox]
    zs = [p.z for p in bbox]
    lat_obj.location = (0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs)))
    lat_obj.scale = (max(xs) - min(xs) + 0.5, max(ys) - min(ys) + 0.5, max(max(zs) - min(zs), 1.0) + 0.5)

    # Lift only the cantilever end lattice points (u == 3), keeping ground end (u == 0) strictly fixed
    for idx, pt in enumerate(lat_data.points):
        u_idx = idx % lat_data.points_u
        if u_idx == lat_data.points_u - 1:
            pt.co_deform.z += cantilever_lift_m / lat_obj.scale.z

    # Order: Lattice -> SubSurf -> Solidify (Blender 5.x safe)
    mod_lat = roof_obj.modifiers.new("Lattice_Control", "LATTICE")
    mod_lat.object = lat_obj
    mod_lat.vertex_group = "VG_CANTILEVER_ZONE"

    mod_sub = roof_obj.modifiers.new("SubSurf", "SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 3

    mod_sol = roof_obj.modifiers.new("Solidify", "SOLIDIFY")
    mod_sol.thickness = 0.35
    mod_sol.offset = -1.0  # Keep the original loft as the underside of this one-sided shell.
    return lat_obj


def add_gn_ridge_rib(roof, struct_coll):
    """Sweep an editable profile along the evaluated roof's underside centreline."""
    mesh = roof.data
    centerline = mesh.attributes.new("Ridge_Centreline", "BOOLEAN", "EDGE")
    for edge, mark in zip(mesh.edges, centerline.data):
        mark.value = all(mesh.vertices[index].co.y == 0.0 for index in edge.vertices)
    outer_shell = roof.vertex_groups.new(name="VG_RIDGE_OUTER_SHELL")
    roof.modifiers["Solidify"].shell_vertex_group = outer_shell.name

    rib = bpy.data.objects.new("STR-Spine_Rib", bpy.data.meshes.new("STR-Spine_Rib_Mesh"))
    struct_coll.objects.link(rib)
    rib.parent = roof

    ng = bpy.data.node_groups.new("GN_Arch_Swept_Rib", "GeometryNodeTree")
    ng.is_modifier = True
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    w_sock = ng.interface.new_socket("RibWidth", in_out="INPUT", socket_type="NodeSocketFloat")
    w_sock.default_value = 0.45
    h_sock = ng.interface.new_socket("RibDepth", in_out="INPUT", socket_type="NodeSocketFloat")
    h_sock.default_value = 0.85

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_roof = nodes.new("GeometryNodeObjectInfo")
    n_roof.transform_space = "RELATIVE"
    n_roof.inputs["Object"].default_value = roof
    n_centerline = nodes.new("GeometryNodeInputNamedAttribute")
    n_centerline.data_type = "BOOLEAN"
    n_centerline.inputs["Name"].default_value = centerline.name
    n_shell = nodes.new("GeometryNodeInputNamedAttribute")
    n_shell.data_type = "FLOAT"
    n_shell.inputs["Name"].default_value = outer_shell.name
    n_underside = nodes.new("FunctionNodeBooleanMath")
    n_underside.operation = "NOT"
    n_intersection = nodes.new("FunctionNodeBooleanMath")
    n_intersection.operation = "AND"
    n_path = nodes.new("GeometryNodeMeshToCurve")
    n_normal = nodes.new("GeometryNodeSetCurveNormal")
    n_normal.inputs["Mode"].default_value = "Z Up"
    n_rect = nodes.new("GeometryNodeCurvePrimitiveQuadrilateral")
    n_rect.mode = "RECTANGLE"
    n_offset = nodes.new("ShaderNodeMath")
    n_offset.operation = "MULTIPLY"
    # Seat the top of the rib slightly into the underside to keep the contact closed.
    n_offset.inputs[1].default_value = 0.45
    n_translation = nodes.new("ShaderNodeCombineXYZ")
    n_profile = nodes.new("GeometryNodeTransform")
    n_c2m = nodes.new("GeometryNodeCurveToMesh")
    n_c2m.inputs["Fill Caps"].default_value = True

    links.new(n_roof.outputs["Geometry"], n_path.inputs["Mesh"])
    links.new(n_centerline.outputs["Attribute"], n_intersection.inputs[0])
    links.new(n_shell.outputs["Attribute"], n_underside.inputs[0])
    links.new(n_underside.outputs["Boolean"], n_intersection.inputs[1])
    links.new(n_intersection.outputs["Boolean"], n_path.inputs["Selection"])
    links.new(n_path.outputs["Curve"], n_normal.inputs["Curve"])
    links.new(n_in.outputs["RibWidth"], n_rect.inputs["Width"])
    links.new(n_in.outputs["RibDepth"], n_rect.inputs["Height"])
    links.new(n_in.outputs["RibDepth"], n_offset.inputs[0])
    links.new(n_offset.outputs["Value"], n_translation.inputs["Y"])
    links.new(n_translation.outputs["Vector"], n_profile.inputs["Translation"])
    links.new(n_rect.outputs["Curve"], n_profile.inputs["Geometry"])
    links.new(n_normal.outputs["Curve"], n_c2m.inputs["Curve"])
    links.new(n_profile.outputs["Geometry"], n_c2m.inputs["Profile Curve"])
    links.new(n_c2m.outputs["Mesh"], n_out.inputs["Geometry"])

    n_roof.location, n_centerline.location, n_shell.location = (-960, 540), (-960, 280), (-960, 80)
    n_underside.location, n_intersection.location = (-730, 80), (-510, 260)
    n_path.location, n_normal.location = (-290, 540), (-90, 540)
    n_in.location, n_rect.location = (-960, -190), (-730, -190)
    n_offset.location, n_translation.location, n_profile.location = (-730, -410), (-510, -410), (-290, -190)
    n_c2m.location, n_out.location = (120, 320), (340, 320)

    mod = rib.modifiers.new("GN_Rib", "NODES")
    mod.node_group = ng
    return rib


def roof_snapshot(obj, fixed_index=None):
    """Read the evaluated roof, keeping stable vertex and face order for comparison."""
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    try:
        return (
            [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices],
            [tuple(face.vertices) for face in mesh.polygons],
            [vertex.index for vertex in mesh.vertices if fixed_index is not None and any(
                group.group == fixed_index and group.weight >= 1.0 - 1e-6 for group in vertex.groups)],
        )
    finally:
        evaluated.to_mesh_clear()


def mesh_summary(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        heights = [(evaluated.matrix_world @ vertex.co).z for vertex in mesh.vertices]
        return {
            "vertices": len(mesh.vertices),
            "faces": len(mesh.polygons),
            "z_range_m": [min(heights), max(heights)],
            "boundary_edges": sum(edge.is_boundary for edge in bm.edges),
            "nonmanifold_interior_edges": sum(not edge.is_boundary and not edge.is_manifold for edge in bm.edges),
            "inconsistent_interior_edges": sum(edge.is_manifold and not edge.is_contiguous for edge in bm.edges),
            "degenerate_faces": sum(face.calc_area() < 1e-10 for face in bm.faces),
        }
    finally:
        bm.free()
        evaluated.to_mesh_clear()


def make_preview(roof, moved, height, face_threshold=0.005):
    """Show the evaluated candidate once, coloring its changed faces."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = roof.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(evaluated, depsgraph=depsgraph)
    marked = [face for face in mesh.polygons if any(moved[i] > face_threshold for i in face.vertices)]
    if not marked:
        bpy.data.meshes.remove(mesh)
        return None
    material_name = "MAT_Diff_Add" if height > 0 else "MAT_Diff_Remove"
    color = (0.045, 0.52, 0.15, 1.0) if height > 0 else (0.65, 0.075, 0.04, 1.0)
    material = bpy.data.materials.get(material_name) or bpy.data.materials.new(material_name)
    material.diffuse_color = color
    shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.65
    if not mesh.materials:
        # Leave the neutral material slot distinct from the preview color.
        neutral = bpy.data.materials.get("MAT_Diff_Base") or bpy.data.materials.new("MAT_Diff_Base")
        mesh.materials.append(neutral)
    mesh.materials.append(material)
    for face in marked:
        face.material_index = len(mesh.materials) - 1
    preview = bpy.data.objects.new(f"PREVIEW_{roof.name}", mesh)
    ensure_collection("Edit_Preview").objects.link(preview)
    preview.matrix_world = evaluated.matrix_world.copy()
    preview["freeform_source"] = roof.name
    roof.hide_render = True
    roof.hide_set(True)
    return preview.name


def apply_local_lift(roof, target_name, fixed_name, height, preview=True):
    target = roof.vertex_groups.get(target_name)
    fixed = roof.vertex_groups.get(fixed_name)
    if target is None or fixed is None or target == fixed:
        raise ValueError("Provide distinct existing target and fixed vertex groups")
    fixed_indices = []
    weights = {}
    for vertex in roof.data.vertices:
        memberships = {group.group: group.weight for group in vertex.groups}
        if memberships.get(fixed.index, 0.0) > 0.0:
            fixed_indices.append(vertex.index)
        elif memberships.get(target.index, 0.0) > 0.0:
            weights[vertex.index] = memberships[target.index]
    if not fixed_indices or not weights:
        raise ValueError("The fixed and remaining editable vertex regions must be nonempty")
    if roof.data.shape_keys is not None and not roof.data.shape_keys.use_relative:
        raise ValueError("Local lift requires relative Shape Keys")
    before, faces_before, evaluated_fixed = roof_snapshot(roof, fixed.index)
    world_z = roof.matrix_world.to_3x3().inverted() @ Vector((0.0, 0.0, height))
    if roof.data.users > 1:
        roof.data = roof.data.copy()
    if roof.data.shape_keys is None:
        roof.shape_key_add(name="Basis", from_mix=False)
    key = roof.shape_key_add(name=f"Edit_Lift_{height:+.2f}m", from_mix=False)
    basis = roof.data.shape_keys.reference_key
    key.relative_key = basis
    key.slider_min, key.slider_max = 0.0, 1.0
    for index, weight in weights.items():
        key.data[index].co = basis.data[index].co + world_z * weight
    key.value = 1.0
    bpy.context.view_layer.update()
    after, faces_after, _ = roof_snapshot(roof)
    if faces_before != faces_after or len(before) != len(after):
        raise ValueError("Local preview requires matching evaluated topology")
    moved = [(b - a).length for a, b in zip(before, after)]
    drift = max((key.data[i].co - basis.data[i].co).length for i in fixed_indices)
    evaluated_drift = max((moved[i] for i in evaluated_fixed), default=None)
    if drift != 0.0 or (evaluated_drift is not None and evaluated_drift > 1e-6):
        raise ValueError("An anchored vertex moved; check the edit groups and modifier stack")
    if max(moved, default=0.0) <= 1e-6:
        raise ValueError("The edit produced no evaluated displacement")
    qa = mesh_summary(roof)
    preview_name = make_preview(roof, moved, height) if preview else None
    return {
        "object": roof.name,
        "shape_key": key.name,
        "moved_vertices": len(weights),
        "fixed_control_vertices": len(fixed_indices),
        "max_fixed_anchor_drift_m": drift,
        "evaluated_fixed_vertices": len(evaluated_fixed),
        "max_evaluated_fixed_anchor_drift_m": evaluated_drift,
        "max_evaluated_displacement_m": max(moved),
        "preview_object": preview_name,
        "preview_mode": ("additive_green" if height > 0 else "subtractive_red") if preview_name else None,
        "roof": qa,
    }


def build_scene(span_x, span_y):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    controls = ensure_collection("Master_Controls")
    controls.hide_render = True
    roof = build_lofted_roof(ensure_collection("Hero_Shell"), span_x=span_x, span_y=span_y)
    attach_lattice_and_stack(roof, controls)
    rib = add_gn_ridge_rib(roof, ensure_collection("Derived_Structure"))
    node = next(node for node in rib.modifiers["GN_Rib"].node_group.nodes
                if node.bl_idname == "GeometryNodeCurveToMesh")
    return {"roof": mesh_summary(roof), "rib": mesh_summary(rib),
            "miter_scale_available": node.inputs.get("Miter Scale") is not None}


def save_new(path):
    if bpy.ops.wm.save_as_mainfile(filepath=str(path)) != {"FINISHED"} or not path.is_file():
        raise RuntimeError(f"Could not save Blender model: {path}")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="create the editable roof demonstration")
    build.add_argument("output", type=Path)
    build.add_argument("--span-x", type=float, default=30.0)
    build.add_argument("--span-y", type=float, default=18.0)
    edit = commands.add_parser("edit", help="apply a bounded local Shape Key and optional preview")
    edit.add_argument("input", type=Path)
    edit.add_argument("output", type=Path)
    edit.add_argument("lift_m", type=float)
    edit.add_argument("--object", default="GEO-Roof_Master")
    edit.add_argument("--target", default="VG_CANTILEVER_ZONE")
    edit.add_argument("--fixed", default="VG_FIXED_GROUND")
    edit.add_argument("--no-preview", action="store_true")
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if output.suffix.lower() != ".blend" or output.exists() or not output.parent.is_dir():
        raise ValueError("Choose a new .blend in an existing output directory")
    if args.command == "build":
        if any(not math.isfinite(span) or span <= 0 for span in (args.span_x, args.span_y)):
            raise ValueError("Spans must be finite positive metre dimensions")
        summary = build_scene(args.span_x, args.span_y)
    else:
        if not math.isfinite(args.lift_m) or args.lift_m == 0.0:
            raise ValueError("Lift must be a finite nonzero metre displacement")
        bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()), load_ui=False, use_scripts=False)
        units = bpy.context.scene.unit_settings
        if units.system != "METRIC" or units.scale_length != 1.0:
            raise ValueError("Use a metric source with one Blender unit per metre")
        roof = bpy.context.scene.objects.get(args.object)
        if roof is None or roof.type != "MESH":
            raise ValueError(f"Mesh object {args.object!r} not found in the active scene")
        if roof.hide_render or roof.hide_get():
            raise ValueError("Use a visible source roof or switch off its existing preview first")
        if any(obj.get("freeform_source") == roof.name for obj in bpy.context.scene.objects):
            raise ValueError("Use the original or a clean candidate without an existing preview")
        summary = apply_local_lift(roof, args.target, args.fixed, args.lift_m, not args.no_preview)
    save_new(output)
    print("@@JSON@@" + json.dumps({"blender_version": bpy.app.version_string,
                                    "output_blend": str(output), **summary}, allow_nan=False))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
