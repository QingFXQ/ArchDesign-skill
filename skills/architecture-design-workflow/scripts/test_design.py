"""Behavioral tests using synthetic office and outdoor-study fixtures."""
from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from design_site import earthwork, positive_volume, routes
from project_state import add_revision, new_project, set_status, validate_state

ROOT = Path(__file__).resolve().parent.parent
OFFICE = ROOT / "assets" / "office-study.json"
SITE = ROOT / "assets" / "site-study.json"


def fixture(path):
    return json.loads(path.read_text(encoding="utf-8"))


def square(x, y, width, depth):
    return {"type": "Polygon", "coordinates": [[[x, y], [x+width, y], [x+width, y+depth],
                                                [x, y+depth], [x, y]]]}


@unittest.skipUnless(importlib.util.find_spec("shapely"), "Shapely geometry dependency unavailable")
class GeometryTests(unittest.TestCase):
    def setUp(self):
        from design_geometry import evaluate, shell_output
        self.evaluate = evaluate
        self.shell = shell_output
        self.data = fixture(OFFICE)

    def test_office_acceptance_uses_room_nets_and_plate_gross(self):
        result = self.evaluate(self.data, "accept")
        self.assertTrue(result["passed"], result["issues"])
        self.assertEqual(result["area_m2"]["gross"], 184)
        self.assertAlmostEqual(result["area_m2"]["net_total"], 168.68)
        self.assertAlmostEqual(result["area_m2"]["net/vertical"], 43.68)
        self.assertAlmostEqual(result["area_m2"]["estimated_room_enclosure"], 15.32)
        self.assertEqual(result["levels"]["L1"]["unexplained_m2"], 0)
        self.assertTrue(result["manual"])

    def test_shell_is_independent_and_void_is_level_specific(self):
        before = self.shell(self.data)
        self.data["rooms"] = [{"anything": "even an incomplete layout cannot change the shell"}]
        self.assertEqual(before, self.shell(self.data))
        self.assertEqual(before["levels"]["L0"]["gross_m2"], 96)
        self.assertEqual(before["levels"]["L1"]["gross_m2"], 88)
        slab = before["meshes"]["level/L1"][0]
        self.assertTrue(all(len(v) == 3 for v in slab["vertices_m"]))

    def test_roof_cut_and_nonorthogonal_mass_meshes_are_closed(self):
        self.data["masses"] = [{"id": "diagonal", "z_range_m": [0, 2],
                               "polygon": {"type": "Polygon", "coordinates": [[[0, 0], [3, 0], [2, 2], [0, 0]]]}}]
        outputs = self.shell(self.data)["meshes"]
        for name in ("roof/west", "mass/diagonal"):
            mesh = outputs[name][0]
            edges = Counter()
            for face in mesh["faces"]:
                edges.update(tuple(sorted(pair)) for pair in zip(face, face[1:]+face[:1]))
            self.assertTrue(all(degree == 2 for degree in edges.values()))
        self.assertGreater(
            max(v[2] for v in outputs["roof/west"][0]["vertices_m"]),
            min(v[2] for v in outputs["roof/west"][0]["vertices_m"]),
        )

    def test_budget_violations_are_visible_during_exploration_and_block_acceptance(self):
        self.data["area_limits_m2"]["net/vertical"]["max"] = 30
        self.data["room_requirements"][0]["budget"].update(min=29, target=29)
        explore = self.evaluate(self.data, "explore")
        strict = self.evaluate(self.data, "accept")
        self.assertTrue(explore["passed"])
        self.assertFalse(explore["declared_checks_clear"])
        self.assertFalse(strict["passed"])
        self.assertEqual({i["id"] for i in strict["issues"] if i["code"] == "budget"},
                         {"work", "net/vertical"})
        self.assertTrue(all(i["severity"] == "warning" for i in explore["issues"]))

    def test_unknown_categories_cannot_silently_pass_area_caps(self):
        self.data["area_limits_m2"]["net/storage"] = {"max": 12}
        with self.assertRaisesRegex(ValueError, "Unknown area metric net/storage"):
            self.evaluate(self.data, "accept")
        self.data["categories"] = ["storage"]
        self.assertEqual(self.evaluate(self.data, "accept")["checks"]["net/storage"]["measured_m2"], 0)

    def test_missing_program_room_and_untallied_space_are_reported(self):
        self.data["rooms"].pop(1)
        result = self.evaluate(self.data, "accept")
        self.assertTrue({"missing_room", "unexplained_area"} <= {i["code"] for i in result["issues"]})
        self.assertAlmostEqual(result["levels"]["L0"]["unexplained_m2"], 30)

    def test_bow_tie_zero_area_and_dissolved_net_never_count(self):
        self.data["rooms"][0]["polygon"] = square(0, 0, 0, 8)
        self.data["rooms"][1]["polygon"] = {"type": "Polygon", "coordinates":
                                          [[[0, 1], [6, 6], [0, 6], [5, 1], [0, 1]]]}
        self.data["rooms"][2]["net_inset_m"] = 2
        result = self.evaluate(self.data, "explore")
        invalid = {i["id"] for i in result["issues"] if i["code"] == "invalid_geometry"}
        self.assertEqual(invalid, {"lobby", "work", "corr"})

    def test_room_outside_after_length_tolerance_and_unclosed_ring_fail(self):
        self.data["rooms"][0]["polygon"] = square(-.1, 0, 6.1, 3)
        self.data["rooms"][1]["polygon"]["coordinates"][0].pop()
        result = self.evaluate(self.data, "accept")
        self.assertIn(("lobby", "outside_plate"), {(i["id"], i["code"]) for i in result["issues"]})
        self.assertIn(("work", "invalid_geometry"), {(i["id"], i["code"]) for i in result["issues"]})

    def test_room_overlap_is_detected_without_double_counting_occupied_area(self):
        self.data["rooms"][1]["polygon"] = square(0, 2, 6, 6)
        result = self.evaluate(self.data, "accept")
        self.assertIn("overlap", {i["code"] for i in result["issues"]})
        self.assertEqual(result["levels"]["L0"]["occupied_outline_m2"], 96)
        self.assertEqual(result["area_m2"]["outline_total"], 190)

    def test_clipped_room_and_probe_are_checked(self):
        self.data["rooms"][1]["candidate_polygon"] = square(0, 3, 8, 5)
        self.data["room_requirements"][0]["budget"].update(max_loss_m2=5, min_width_m=5)
        result = self.evaluate(self.data, "accept")
        self.assertTrue({"clipped_room", "size", "narrow"} <= {i["code"] for i in result["issues"]})

    def test_cut_driven_candidate_does_not_change_plate_or_source(self):
        from design_geometry import adapt_candidate, polygon, read_shell
        plate = read_shell(self.data)["L1"][0]
        room = polygon(square(6, 0, 3, 8), "candidate")
        available, removed = adapt_candidate(room, plate)
        self.assertEqual(removed, 8)
        self.assertEqual(available.area, 16)
        self.assertEqual(room.area, 24)
        self.assertEqual(plate.area, 88)

    def test_invalid_opening_and_wrong_level_leave_destinations_unreachable(self):
        changed = self.data["connections"][1]
        changed["segment"] = [[1, 2], [2.2, 2]]
        self.data["connections"][-1]["to_xyz"][2] = 4.1
        result = self.evaluate(self.data, "accept")
        seen = {(i["code"], i["id"]) for i in result["issues"]}
        self.assertIn(("door_opening", "office-door"), seen)
        self.assertIn(("required_opening", "work"), seen)
        self.assertIn(("vertical_connection", "landings"), seen)
        self.assertIn(("unreachable", "upper-work"), seen)

    def test_explained_structure_cannot_overlap_rooms(self):
        self.data["explained_areas"] = [{"level": "L0", "polygon": square(0, 0, 1, 1),
                                          "category": "structure", "reason": "fixture"}]
        result = self.evaluate(self.data, "accept")
        self.assertIn("explained_area_overlap", {i["code"] for i in result["issues"]})

    def test_outdoor_area_is_separate_from_gross(self):
        self.data["outdoor_areas"] = [{"id": "garden", "polygon": square(0, -2, 3, 2)}]
        result = self.evaluate(self.data, "accept")
        self.assertEqual(result["area_m2"]["outdoor_total"], 6)
        self.assertEqual(result["area_m2"]["gross"], 184)


class OfflineHelperTests(unittest.TestCase):
    def test_sloped_member_inset_and_ruled_panel_residual(self):
        from arch_geom_helpers import RuledSurface, member_end_inset
        inset = member_end_inset([0, 0, 0], [1, 0, 1], .15, .225, [0, 1, 0], [0, 0, 1])
        self.assertAlmostEqual(inset, .1125)
        surface = RuledSurface([0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, .4])
        panel = surface.quad_frame_residual(0, 1, 0, 1)
        self.assertGreater(panel["out_of_plane_residual_m"], 0)

    def test_opening_decomposition_preserves_wall_area(self):
        from arch_geom_helpers import signed_area_2d, wall_pieces_convex
        wall = [(0, 0), (10, 0), (10, 4), (0, 4)]
        pieces = wall_pieces_convex(wall, [(3, 6, 1, 3)])
        self.assertAlmostEqual(sum(abs(signed_area_2d(p)) for p in pieces), 34)

    def test_sat_four_relations_and_rotated_bearing(self):
        import numpy as np
        from arch_geom_helpers import OrientedBox, sat_box_relation
        def make(name, center, axes=None, half=(.5, .5, .1)):
            return OrientedBox(name, np.asarray(center, float), np.eye(3) if axes is None else axes, np.asarray(half, float))
        base = make("base", [0, 0, 0])
        self.assertEqual(sat_box_relation(base, make("top", [0, 0, .2]))["status"], "effective_bearing")
        self.assertEqual(sat_box_relation(base, make("embed", [0, 0, .19]))["status"], "interpenetration")
        self.assertEqual(sat_box_relation(base, make("side", [1, 0, 0]))["status"], "surface_contact_only")
        self.assertEqual(sat_box_relation(base, make("away", [0, 0, .21]))["status"], "separated")
        angle = np.pi / 4
        rotated = np.array([[np.cos(angle), -np.sin(angle), 0], [np.sin(angle), np.cos(angle), 0], [0, 0, 1]])
        self.assertEqual(sat_box_relation(make("wide", [0, 0, 0], rotated, (1, 1, .1)),
                                          make("rotated", [1.2, 0, .2], rotated, (1, 1, .1)))["status"],
                         "effective_bearing")

    def test_visual_effect_no_effect_visible_noise_and_small_roi(self):
        import numpy as np
        from visual_effect_check import evaluate_visual_effect
        a = np.zeros((32, 32, 3), dtype=np.uint8)
        b = a.copy()
        roi = np.ones((32, 32), dtype=np.uint8)
        self.assertEqual(evaluate_visual_effect(a, b, a, roi)["verdict"], "NO_EFFECT")
        changed = a.copy(); changed[8:24, 8:24] = 100
        self.assertEqual(evaluate_visual_effect(a, b, changed, roi)["verdict"], "VISIBLE")
        noisy = b.copy(); noisy[::2] = 80
        self.assertEqual(evaluate_visual_effect(a, noisy, a, roi)["reason"], "baseline_noise_too_high")
        self.assertEqual(evaluate_visual_effect(a, b, a, np.zeros_like(roi))["reason"], "too_few_pixels")


class StageTests(unittest.TestCase):
    def test_revision_advances_by_stage_and_revisiting_history_keeps_lineage(self):
        state = new_project(["concept", "develop"])
        prep = add_revision(state, "concept", "first")
        revised = add_revision(state, "concept", "revised")
        third = add_revision(state, "develop", "detail")
        restored = add_revision(state, "develop", "use original", source=prep["id"])
        self.assertEqual(third["id"], "develop/V1")
        self.assertEqual(third["source"], revised["id"])
        self.assertIsNone(third["approval"])
        self.assertEqual(restored["id"], "develop/V2")
        self.assertEqual(restored["source"], "concept/V1")
        self.assertEqual(restored["parent"], "develop/V1")
        self.assertIsNone(restored["approval"])
        validate_state(state)

    def test_explicit_approval_requirement_checks_stage_changes_and_historical_sources(self):
        state = new_project(["concept", "develop"])
        prep = add_revision(state, "concept", "first", require_approval=True)
        with self.assertRaisesRegex(ValueError, "approval basis"):
            add_revision(state, "develop", "detail", require_approval=True)
        approval = {"by": "user", "basis": "select concept for detailing"}
        third = add_revision(state, "develop", "detail", approval=approval, require_approval=True)
        with self.assertRaisesRegex(ValueError, "noncurrent revision"):
            add_revision(state, "develop", "use original", source=prep["id"], require_approval=True)
        restored = add_revision(
            state, "develop", "use original", source=prep["id"], approval=approval,
            require_approval=True,
        )
        self.assertEqual(third["approval"], approval)
        self.assertEqual(restored["approval"], approval)
        validate_state(state)

    def test_pause_blocks_revisions_until_approval_to_resume(self):
        state = new_project(["concept"])
        add_revision(state, "concept", "first")
        set_status(state, "paused", "await review")
        with self.assertRaisesRegex(ValueError, "paused"):
            add_revision(state, "concept", "attempt")
        with self.assertRaises(ValueError):
            set_status(state, "active", "attempt")
        set_status(state, "active", "review supplied", {"by": "user", "basis": "feedback received"})
        add_revision(state, "concept", "after feedback")
        validate_state(state)
        bad = deepcopy(state)
        bad["status_history"][1]["after_revisions"] = 2
        with self.assertRaisesRegex(ValueError, "paused"):
            validate_state(bad)

    def test_existing_artifact_path_is_not_reused(self):
        state = new_project(["study"])
        add_revision(state, "study", "first", artifacts=["study/v1.blend"])
        with self.assertRaisesRegex(ValueError, "unique"):
            add_revision(state, "study", "attempt", artifacts=["study/./v1.blend"])

    def test_cli_failure_preserves_state_file_and_releases_lock(self):
        script = ROOT/"scripts/project_state.py"
        with TemporaryDirectory() as folder:
            path = Path(folder)/"project.json"
            subprocess.run([sys.executable, str(script), str(path), "init", "study", "detail"],
                           check=True, capture_output=True)
            before = path.read_bytes()
            record = [sys.executable, str(script), str(path), "record", "detail", "--note", "try"]
            result = subprocess.run([*record, "--require-approval"], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"approval basis", result.stderr)
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse(path.with_name(path.name+".lock").exists())

            result = subprocess.run(record, check=True, capture_output=True)
            revision = json.loads(result.stdout)
            self.assertEqual(revision["id"], "detail/V1")
            self.assertIsNone(revision["approval"])
            self.assertEqual(json.loads(path.read_bytes())["revisions"], [revision])


class SiteTests(unittest.TestCase):
    def test_mixed_sign_triangle_and_material_conversion(self):
        result = earthwork(fixture(SITE)["earthwork"])
        self.assertAlmostEqual(result["cut_m3_bank"], 1/6)
        self.assertAlmostEqual(result["geometric_fill_m3"], 5/6)
        case = result["material_cases"]["assumed"]
        self.assertAlmostEqual(case["available_m3_compacted"], .12)
        self.assertAlmostEqual(case["balance_m3_compacted"], .12 - 5/6 - .1)

    def test_triangle_integral_all_fill_zero_or_symmetric(self):
        self.assertEqual(positive_volume(3, [3, 3, 3]), 9)
        self.assertEqual(positive_volume(3, [0, -1, -5]), 0)
        self.assertEqual(positive_volume(3, [-2, 0, 0]), 0)
        self.assertEqual(positive_volume(3, [0, 0, 0]), 0)
        self.assertAlmostEqual(positive_volume(4, [1, -1, 0]), 2/3)

    def test_duplicate_or_degenerate_triangles_fail(self):
        data = fixture(SITE)["earthwork"]
        data["triangles"].append([2, 1, 0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            earthwork(data)
        data["triangles"] = [[0, 0, 1]]
        with self.assertRaisesRegex(ValueError, "indices"):
            earthwork(data)

    def test_grade_and_valid_directed_return(self):
        data = fixture(SITE)["paths"]
        result = routes(data)
        self.assertTrue(result["passed"])
        self.assertEqual(result["routes"]["arrival_path"]["peak_absolute_grade_pct"], 4)
        self.assertIsNone(result["routes"]["elevator"]["segments"][0]["grade_pct"])
        data["routes"][0]["direction"] = "forward"
        data["routes"][0]["max_grade_pct"] = 3.9
        result = routes(data)
        self.assertEqual({i["code"] for i in result["issues"]}, {"grade", "return_missing"})

    def test_disconnected_join_reports_z_mismatch(self):
        data = fixture(SITE)["paths"]
        data["nodes"].append({"id": "other", "xyz": [10, 0, .5]})
        data["joins"] = [["garden", "other"]]
        self.assertEqual(routes(data)["issues"][0]["code"], "join_gap")


class SurfaceCraftAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import surfacecraft_cli
        cls.adapter = surfacecraft_cli

    def test_metre_obj_scales_coordinates_and_keeps_geometry_only(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "roof.obj"
            scaled = Path(folder) / "roof_mm.obj"
            source.write_text(
                "# tiny roof\nv 1 0 0\nv 0 2 0\nv 0 0 0.5\n"
                "vt 0 0\nvn 0 0 1\nf 1/1/1 2/1/1 3/1/1\n",
                encoding="utf-8",
            )
            self.assertEqual(self.adapter.scale_obj_to_mm(source, scaled), 3)
            lines = scaled.read_text(encoding="ascii").splitlines()
            self.assertEqual(lines[1:4], ["v 1000 0 0", "v 0 2000 0", "v 0 0 500"])
            self.assertEqual(lines[4], "f 1 2 3")
            self.assertFalse(any(line.startswith(("vt ", "vn ")) for line in lines))

    def test_nonfinite_vertex_is_rejected(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "bad.obj"
            scaled = Path(folder) / "bad_mm.obj"
            source.write_text("v 0 nan 1\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="ascii")
            with self.assertRaisesRegex(ValueError, "Invalid OBJ vertex at line 1"):
                self.adapter.scale_obj_to_mm(source, scaled)

    def test_batch_has_default_sized_order_and_explicit_millimetres(self):
        batch = self.adapter.build_autosurface_batch(36, 350)
        commands = batch["commands"]
        self.assertEqual(
            [item["command"] for item in commands],
            ["mesh.import", "quad.create", "surface.auto", "export.step", "import.step",
             "deviation.stats", "surface.thicken", "export.step", "import.step"],
        )
        self.assertEqual(commands[0]["params"]["units"], "mm")
        self.assertEqual(commands[0]["params"]["path"], "roof_mm.obj")
        self.assertEqual(commands[1]["params"]["target_quads"], 36)
        self.assertEqual(commands[2]["params"]["tolerance"], 5.0)
        self.assertEqual(commands[5]["params"]["against"], 4)
        self.assertEqual(commands[5]["params"]["facing"], False)
        self.assertEqual(commands[6]["params"]["thickness"], 350)

    @staticmethod
    def valid_fit_report():
        results = [
            {"vertices": 3, "source_units": "mm", "scale_factor": 1.0,
             "bbox_min": [0, 0, 0], "bbox_max": [1000, 1000, 500]}, {},
            {"blocks": [{"patches": 2}], "within_tolerance": True, "max": 4.5}, {},
            {"bodies": [4], "refused": []},
            {"stats": {"min": -4.0, "max": 4.5, "rms": 2.0, "count": 3,
                       "unmeasured": 0, "not_facing": 0}},
            {"faces": 6}, {"content": "solids", "bodies": 1},
            {"bodies": [5], "faces": [6], "refused": []},
        ]
        return {"ok": True, "steps": [
            {"ok": True, "command": str(i), "result": result} for i, result in enumerate(results)
        ]}

    def test_fit_gates_negative_deviation_unmeasured_samples_and_bad_solid(self):
        base = self.valid_fit_report()
        accepted = self.adapter.evaluate_autosurface_report(base, 3)
        self.assertTrue(accepted["passed"])
        self.assertEqual(accepted["step_sheet_max_abs_mm"], 4.5)

        cases = []
        too_negative = deepcopy(base)
        too_negative["steps"][5]["result"]["stats"]["min"] = -5.01
        cases.append(("negative deviation magnitude", too_negative))
        missing = deepcopy(base)
        missing["steps"][5]["result"]["stats"]["unmeasured"] = 1
        cases.append(("unmeasured vertex", missing))
        bad_solid = deepcopy(base)
        bad_solid["steps"][8]["result"]["refused"] = ["body rejected"]
        cases.append(("refused STEP solid", bad_solid))
        for label, report in cases:
            with self.subTest(label=label):
                result = self.adapter.evaluate_autosurface_report(report, 3)
                self.assertFalse(result["passed"])



@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy unavailable")
class NewWorkflowRegressionTests(unittest.TestCase):
    def test_egress_winding_path_exceeds_limit_and_blocked_diagonal_prevents_corner_crossing(self):
        import numpy as np
        from arch_geom_helpers import verify_egress_dijkstra
        winding = np.ones((9, 9), dtype=bool)
        winding[1:8, 4] = False
        winding[4, 4] = True
        measured = verify_egress_dijkstra(winding, [(0, 0)], res_m=1.0, limit_m=8.0)
        self.assertFalse(measured["passed"])
        self.assertGreater(measured["max_travel_m"], 8.0)

        isolated = np.array([[True, False], [False, True]])
        blocked = verify_egress_dijkstra(isolated, [(0, 0)], res_m=1.0, limit_m=5.0)
        self.assertFalse(blocked["passed"])
        self.assertEqual(blocked["unreachable_cells"], 1)
        self.assertTrue(np.isinf(blocked["distance_field_m"][1, 1]))
        self.assertTrue(np.isnan(blocked["distance_field_m"][0, 1]))

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "SciPy unavailable")
    @unittest.skipUnless(importlib.util.find_spec("shapely"), "Shapely unavailable")
    def test_laguerre_targets_balance(self):
        import numpy as np
        from shapely.geometry import Polygon
        from layout_solvers import solve_laguerre_power_diagram
        sites = np.array([[1., 5.], [5., 5.], [9., 5.]])
        anchors = np.array([[1., 5.], [5., 5.], [9., 5.]])
        polygon = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        result = solve_laguerre_power_diagram(
            sites, anchors, [30., 40., 30.], 1.0, site_polygon=polygon,
        )
        self.assertTrue(result["success"])
        self.assertAlmostEqual(sum(result["actual_areas"]), polygon.area, places=4)
        self.assertLess(max(abs(x) for x in result["area_error"]), 1.0)


    @unittest.skipUnless(importlib.util.find_spec("scipy"), "SciPy unavailable")
    def test_hotel_rooms_satisfy_deluxe_ratio_and_frontage(self):
        from layout_solvers import optimize_hotel_typical_floor
        hotel = optimize_hotel_typical_floor([12, 12], min_deluxe_ratio=.25, min_rooms=4)
        self.assertTrue(hotel["success"])
        self.assertGreaterEqual(hotel["deluxe_ratio"], .25)
        self.assertTrue(all(room["frontage_m"] > 0 for room in hotel["rooms"]))

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "SciPy unavailable")
    def test_library_assignment_satisfies_daylight_and_default_neighbor_grade(self):
        import numpy as np
        from layout_solvers import optimize_library_acoustic_daylight
        daylight = np.array([[3, 3, 3], [3, 0, 3], [3, 3, 3]])
        levels = {"reading": 0, "buffer": 1, "stacks": 2}
        result = optimize_library_acoustic_daylight(
            daylight, {"reading": 4, "buffer": 4, "stacks": 1}, levels,
            min_daylight={"reading": 3}, max_daylight={"stacks": 1},
        )
        self.assertTrue(result["success"])
        assignment = result["assignment"]
        self.assertEqual(result["counts"], {"reading": 4, "buffer": 4, "stacks": 1})
        self.assertTrue(np.all(daylight[assignment == "reading"] >= 3))
        self.assertTrue(np.all(daylight[assignment == "stacks"] <= 1))
        grade = np.vectorize(levels.__getitem__)(assignment)
        self.assertTrue(np.all(np.abs(np.diff(grade, axis=0)) <= 1))
        self.assertTrue(np.all(np.abs(np.diff(grade, axis=1)) <= 1))

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "SciPy unavailable")
    def test_library_infeasible_acoustic_adjacency_fails(self):
        import numpy as np
        from layout_solvers import optimize_library_acoustic_daylight
        result = optimize_library_acoustic_daylight(
            np.ones((1, 2)), {"quiet": 1, "active": 1}, {"quiet": 0, "active": 2},
        )
        self.assertFalse(result["success"])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "SciPy unavailable")
    def test_shapeop_planarization_preserves_fixed_boundary(self):
        import numpy as np
        from layout_solvers import planarize_pq_shapeop
        vertices = np.array([[0., 0., 0.], [1., 0., 0.], [1., 1., .2], [0., 1., 0.]])
        from layout_solvers import quad_planarity_warp_mm
        original_warp = quad_planarity_warp_mm(vertices, [[0, 1, 2, 3]]).max()
        result = planarize_pq_shapeop(vertices, [[0, 1, 2, 3]], fixed_set=[0, 1, 3])
        self.assertLess(result["max_warp_mm"], original_warp)
        np.testing.assert_array_equal(result["vertices"][[0, 1, 3]], vertices[[0, 1, 3]])

    def test_auto_quads_parses_positive_integers_and_preserves_order(self):
        import argparse
        from surfacecraft_cli import parse_quads_ladder
        self.assertEqual(parse_quads_ladder("80,36,64"), [80, 36, 64])
        for value in ("36,0,80", "x,36", ""):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                parse_quads_ladder(value)

    def test_autosurface_ladder_stops_after_second_attempt_passes(self):
        from unittest.mock import patch
        import surfacecraft_cli
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source, cli = root / "roof.obj", root / "surfacecraft.exe"
            source.write_text("fixture", encoding="ascii")
            cli.write_text("fixture", encoding="ascii")
            calls = []
            def attempt(src, output, executable, quads, thickness, timeout, *, keep_unqualified=False):
                calls.append(quads)
                output.mkdir()
                (output / ("roof.step" if quads == 64 else "unqualified_roof.step")).write_text("STEP")
                return {"passed": quads == 64, "step_sheet_max_abs_mm": 8.0 if quads == 36 else 4.0,
                        "measured_vertices": 20}
            with patch.object(surfacecraft_cli, "run_autosurface", side_effect=attempt):
                result = surfacecraft_cli.run_autosurface_ladder(
                    source, root / "out", cli, [36, 64, 80], 350, 1.0,
                )
            self.assertTrue(result["passed"])
            self.assertEqual(calls, [36, 64])
            self.assertEqual([x["target_quads"] for x in result["attempts"]], [36, 64])
            self.assertEqual(result["selected_target_quads"], 64)
            self.assertTrue((root / "out" / "roof.step").is_file())

    def test_autosurface_ladder_all_fail_keeps_best_unqualified_only(self):
        from unittest.mock import patch
        import surfacecraft_cli
        with TemporaryDirectory() as folder:
            root = Path(folder)
            source, cli = root / "roof.obj", root / "surfacecraft.exe"
            source.write_text("fixture", encoding="ascii")
            cli.write_text("fixture", encoding="ascii")
            def attempt(src, output, executable, quads, thickness, timeout, *, keep_unqualified=False):
                output.mkdir()
                (output / "unqualified_roof.step").write_text(str(quads))
                return {"passed": False, "step_sheet_max_abs_mm": float(100 - quads),
                        "measured_vertices": 20}
            with patch.object(surfacecraft_cli, "run_autosurface", side_effect=attempt):
                result = surfacecraft_cli.run_autosurface_ladder(
                    source, root / "out", cli, [36, 64], 350, 1.0,
                )
            self.assertFalse(result["passed"])
            self.assertEqual(result["selected_target_quads"], 64)
            self.assertTrue((root / "out" / "best_unqualified.step").is_file())
            self.assertFalse((root / "out" / "roof.step").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
