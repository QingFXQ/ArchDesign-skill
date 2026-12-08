"""Offline unit tests for architectural sculpting and reference-driven modeling cores."""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_edit_core as ref_core
import sculpt_core


def _make_roof_grid(nx: int = 12, ny: int = 8, span_x: float = 30.0, span_y: float = 18.0):
    verts = []
    for ix in range(nx + 1):
        u = ix / nx
        x = u * span_x
        for iy in range(ny + 1):
            v = (iy / ny) - 0.5
            y = v * span_y
            z = 6.0 * (u ** 1.5) + 1.2 * math.sin(math.pi * u) * (1.0 - 4.0 * v * v)
            verts.append((x, y, z))
    faces = []
    stride = ny + 1
    for ix in range(nx):
        for iy in range(ny):
            a = ix * stride + iy
            b = (ix + 1) * stride + iy
            c = (ix + 1) * stride + (iy + 1)
            d = ix * stride + (iy + 1)
            faces.append((a, b, c, d))
    return np.asarray(verts, dtype=np.float64), faces


class SculptCoreTests(unittest.TestCase):
    def setUp(self):
        self.verts, self.faces = _make_roof_grid()
        self.ground_mask = sculpt_core.mask_by_height(self.verts, z_max=0.05)

    def test_ground_anchor_frozen_across_all_brushes(self):
        ops = [
            {"op": "grab", "center": [28.0, 0.0, 6.0], "delta": [0.0, 0.0, 1.5], "radius": 8.0},
            {"op": "draw", "center": [18.0, 2.0, 4.0], "radius": 6.0, "depth_m": 0.6},
            {"op": "inflate", "center": [15.0, -3.0, 3.0], "radius": 5.0, "amount_m": 0.35},
            {"op": "smooth", "center": [15.0, 0.0, 3.5], "radius": 6.0, "strength": 0.5, "iterations": 2},
            {"op": "flatten", "center": [24.0, 0.0, 5.5], "radius": 5.0, "strength": 0.7},
            {"op": "pinch", "center": [20.0, 4.0, 4.5], "radius": 5.0, "strength": 0.3},
            {"op": "crease", "center": [22.0, -2.0, 4.8], "radius": 5.0, "depth_m": 0.4},
            {
                "op": "stroke",
                "brush": "draw",
                "points": [[10.0, -4.0, 2.0], [18.0, 0.0, 4.0], [26.0, 4.0, 5.5]],
                "radius": 4.0,
                "depth_m": 0.5,
            },
        ]
        after, _, summary = sculpt_core.apply_sculpt_ops(self.verts, self.faces, ops, mask=self.ground_mask)
        self.assertEqual(summary["max_frozen_drift_m"], 0.0)
        self.assertGreater(summary["moved_vertices"], 20)
        self.assertGreater(summary["max_displacement_m"], 0.5)
        self.assertEqual(len(summary["steps"]), len(ops))
        # Verify exact zero drift on ground vertices
        frozen = self.ground_mask >= 1.0 - 1e-9
        np.testing.assert_allclose(after[frozen], self.verts[frozen], atol=0.0)

    def test_symmetry_off_by_default_and_optional_y_symmetry(self):
        # Off-center grab at y=+5m should not move y=-5m when symmetry is None
        after_asym, _ = sculpt_core.brush_grab(
            self.verts, self.faces, center=(15.0, 5.0, 3.0), delta=(0.0, 0.0, 1.0), radius=3.5
        )
        neg_y = self.verts[:, 1] < -2.0
        np.testing.assert_allclose(after_asym[neg_y], self.verts[neg_y], atol=1e-9)

        # With symmetry_axis="Y", negative-Y side moves symmetrically
        after_sym, _ = sculpt_core.brush_grab(
            self.verts, self.faces, center=(15.0, 5.0, 3.0), delta=(0.0, 0.0, 1.0), radius=3.5, symmetry_axis="Y"
        )
        self.assertGreater(float(np.linalg.norm(after_sym[neg_y] - self.verts[neg_y], axis=1).max()), 0.2)

    def test_raycast_and_closest_point(self):
        hit = sculpt_core.raycast_mesh(self.verts, self.faces, (15.0, 0.0, 20.0), (0.0, 0.0, -1.0))
        self.assertIsNotNone(hit)
        self.assertAlmostEqual(hit["point"][0], 15.0, places=3)
        self.assertAlmostEqual(hit["point"][1], 0.0, places=3)
        self.assertGreater(hit["point"][2], 2.0)

        cp = sculpt_core.closest_point_on_surface(self.verts, self.faces, (15.0, 0.0, 10.0))
        self.assertLess(cp["distance"], 8.0)


class ReferenceEditCoreTests(unittest.TestCase):
    def _synthetic_silhouette(self, h: int = 80, w: int = 120, peak_row: int = 20):
        img = np.full((h, w, 3), 245, dtype=np.uint8)
        for col in range(10, w - 10):
            t = (col - 10) / (w - 20)
            top = int(h - 15 - (h - 15 - peak_row) * math.sin(math.pi * t))
            img[top : h - 10, col] = (50, 55, 65)
        return img

    def test_silhouette_extraction_comparison_and_roof_synthesis(self):
        ref_img = self._synthetic_silhouette(peak_row=18)
        cand_img = self._synthetic_silhouette(peak_row=22)
        ref_m = ref_core.extract_silhouette_mask(ref_img)
        cand_m = ref_core.extract_silhouette_mask(cand_img)

        edges = ref_core.extract_contour_edges(ref_m)
        self.assertGreater(int(np.count_nonzero(edges)), 50)

        cmp = ref_core.compare_silhouettes(ref_m, cand_m)
        self.assertGreater(cmp["iou"], 0.85)
        self.assertLess(cmp["iou"], 1.0)

        verts, faces = ref_core.silhouette_profiles_to_roof_grid(ref_m, cand_m, 36.0, 20.0, 8.5, nx=10, ny=6)
        self.assertEqual(verts.shape, (77, 3))
        self.assertEqual(len(faces), 60)
        self.assertAlmostEqual(float(verts[:, 2].max()), 8.5, delta=0.5)

    def test_camera_ray_projection_to_mesh_sculpt(self):
        verts, faces = _make_roof_grid()
        ro, rd = ref_core.camera_uv_to_world_ray(
            0.5, 0.5, eye=(15.0, -35.0, 14.0), aim=(15.0, 0.0, 3.0), fov_x_deg=45.0, aspect=16.0 / 9.0
        )
        hit = sculpt_core.raycast_mesh(verts, faces, ro, rd)
        self.assertIsNotNone(hit)
        after, info = sculpt_core.brush_draw(verts, faces, hit["point"], radius=4.5, depth_m=0.8)
        self.assertGreater(info["moved_vertices"], 5)
        self.assertAlmostEqual(info["max_displacement_m"], 0.8, delta=0.25)

    def test_sobel_edge_map(self):
        img = self._synthetic_silhouette()
        edges = ref_core.sobel_edge_map(img)
        self.assertEqual(edges.shape, img.shape[:2])
        self.assertGreater(int(np.count_nonzero(edges)), 100)


if __name__ == "__main__":
    unittest.main()
