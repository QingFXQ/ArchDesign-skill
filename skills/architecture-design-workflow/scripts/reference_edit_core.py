"""Pure-Python reference-image silhouette, projection, and contour comparison core.

MIT License (clean-room implementation for ArchDesign-skill).
No Blender or OpenCV dependency required (uses NumPy + optional Pillow).
Integrates with visual_effect_check.py for fixed-camera before/after verification.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np


def extract_silhouette_mask(
    image_rgb: np.ndarray,
    bg_color: tuple[float, float, float] | None = None,
    threshold: float = 18.0,
) -> np.ndarray:
    """Extract a 2D boolean foreground silhouette mask from a reference or clay render."""
    arr = np.asarray(image_rgb, dtype=np.float32)
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr], axis=-1)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError("Expected (H, W, 3) RGB image array")
    rgb = arr[:, :, :3]
    if bg_color is None:
        # Estimate background from image border pixels
        border = np.concatenate([rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1]], axis=0)
        bg = np.median(border, axis=0)
    else:
        bg = np.asarray(bg_color, dtype=np.float32)
    dist = np.linalg.norm(rgb - bg[None, None, :], axis=2)
    return dist > float(threshold)


def extract_contour_edges(mask: np.ndarray) -> np.ndarray:
    """Extract 1-pixel morphological boundary of a boolean silhouette mask."""
    m = np.asarray(mask, dtype=bool)
    if m.ndim != 2:
        raise ValueError("mask must be 2D")
    p = np.pad(m, 1, mode="constant", constant_values=False)
    eroded = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return m & ~eroded


def compare_silhouettes(ref_mask: np.ndarray, cand_mask: np.ndarray) -> dict[str, Any]:
    """Compare two aligned 2D silhouettes using IoU, coverage, and bounding-box alignment."""
    a = np.asarray(ref_mask, dtype=bool)
    b = np.asarray(cand_mask, dtype=bool)
    if a.shape != b.shape or a.ndim != 2:
        raise ValueError("ref_mask and cand_mask must be same-shape 2D boolean arrays")
    inter = int(np.count_nonzero(a & b))
    union = int(np.count_nonzero(a | b))
    iou = (inter / union) if union > 0 else 1.0
    only_ref = int(np.count_nonzero(a & ~b))
    only_cand = int(np.count_nonzero(b & ~a))

    def _bbox_norm(m: np.ndarray) -> list[float] | None:
        ys, xs = np.nonzero(m)
        if len(xs) == 0:
            return None
        h, w = m.shape
        return [
            round(float(xs.min()) / w, 4),
            round(float(ys.min()) / h, 4),
            round(float(xs.max()) / w, 4),
            round(float(ys.max()) / h, 4),
        ]

    return {
        "iou": round(float(iou), 4),
        "intersection_pixels": inter,
        "union_pixels": union,
        "under_covered_pixels": only_ref,
        "over_extended_pixels": only_cand,
        "ref_bbox_norm": _bbox_norm(a),
        "cand_bbox_norm": _bbox_norm(b),
    }


def extract_profile_height_curve(
    mask: np.ndarray,
    span_m: float,
    height_m: float,
    samples: int = 24,
) -> list[list[float]]:
    """Sample top-ridge elevation curve (x_m, z_m) from a 2D elevation silhouette mask."""
    m = np.asarray(mask, dtype=bool)
    h, w = m.shape
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        raise ValueError("Empty silhouette mask")
    x0, x1 = int(xs.min()), int(xs.max())
    y0, y1 = int(ys.min()), int(ys.max())  # y=0 is top of image
    px_span_x = max(1, x1 - x0)
    px_span_y = max(1, y1 - y0)

    cols = np.linspace(x0, x1, max(2, int(samples))).astype(int)
    profile: list[list[float]] = []
    for col in cols:
        col_ys = np.nonzero(m[:, col])[0]
        x_m = ((col - x0) / px_span_x) * float(span_m)
        if len(col_ys) == 0:
            z_m = 0.0
        else:
            top_y = int(col_ys.min())
            z_m = ((y1 - top_y) / px_span_y) * float(height_m)
        profile.append([round(float(x_m), 4), round(float(z_m), 4)])
    return profile


def silhouette_profiles_to_roof_grid(
    front_mask: np.ndarray,
    side_mask: np.ndarray,
    span_x: float,
    span_y: float,
    max_height_m: float,
    nx: int = 16,
    ny: int = 10,
) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
    """Synthesize a clean editable architectural roof/mass grid from front + side silhouettes."""
    front_curve = np.asarray(extract_profile_height_curve(front_mask, span_x, max_height_m, nx + 1))
    side_curve = np.asarray(extract_profile_height_curve(side_mask, span_y, max_height_m, ny + 1))
    side_max = max(float(side_curve[:, 1].max()), 1e-6)
    side_factor = side_curve[:, 1] / side_max  # normalized transverse modulation in [0, 1]

    verts = []
    for ix in range(nx + 1):
        x = float(front_curve[ix, 0])
        z_front = float(front_curve[ix, 1])
        for iy in range(ny + 1):
            y = float(side_curve[iy, 0]) - 0.5 * span_y
            # Combine front longitudinal silhouette with side transverse profile
            z = z_front * (0.35 + 0.65 * float(side_factor[iy]))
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


def camera_uv_to_world_ray(
    u: float,
    v: float,
    eye: tuple[float, float, float] | np.ndarray,
    aim: tuple[float, float, float] | np.ndarray,
    fov_x_deg: float = 49.134,
    aspect: float = 16.0 / 9.0,
    up: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> tuple[np.ndarray, np.ndarray]:
    """Convert normalized image coordinates (u in [0,1] left->right, v in [0,1] top->bottom) to a 3D world ray."""
    eye_v = np.asarray(eye, dtype=np.float64)
    aim_v = np.asarray(aim, dtype=np.float64)
    fwd = aim_v - eye_v
    f_len = float(np.linalg.norm(fwd))
    if f_len < 1e-9:
        raise ValueError("eye and aim must differ")
    fwd /= f_len

    up_v = np.asarray(up, dtype=np.float64)
    right = np.cross(fwd, up_v)
    r_len = float(np.linalg.norm(right))
    right = right / r_len if r_len > 1e-9 else np.array([1.0, 0.0, 0.0])
    cam_up = np.cross(right, fwd)
    cam_up /= max(float(np.linalg.norm(cam_up)), 1e-9)

    half_w = math.tan(math.radians(fov_x_deg) * 0.5)
    half_h = half_w / max(float(aspect), 1e-6)
    ndc_x = (2.0 * float(u) - 1.0) * half_w
    ndc_y = (1.0 - 2.0 * float(v)) * half_h
    ray_dir = fwd + right * ndc_x + cam_up * ndc_y
    ray_dir /= max(float(np.linalg.norm(ray_dir)), 1e-9)
    return eye_v, ray_dir


def sobel_edge_map(image_rgb: np.ndarray, threshold: float = 28.0) -> np.ndarray:
    """Pure-NumPy Sobel contour extraction (fallback when OpenCV is absent)."""
    arr = np.asarray(image_rgb, dtype=np.float32)
    gray = arr.mean(axis=2) if arr.ndim == 3 else arr
    p = np.pad(gray, 1, mode="reflect")
    gx = -p[:-2, :-2] + p[:-2, 2:] - 2.0 * p[1:-1, :-2] + 2.0 * p[1:-1, 2:] - p[2:, :-2] + p[2:, 2:]
    gy = -p[:-2, :-2] - 2.0 * p[:-2, 1:-1] - p[:-2, 2:] + p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]
    mag = np.hypot(gx, gy)
    return (mag >= float(threshold)).astype(np.uint8) * 255
