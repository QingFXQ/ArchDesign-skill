"""Pure-NumPy architectural sculpting engine for headless batch and Blender mesh ops.

MIT License (clean-room implementation for ArchDesign-skill).
All coordinates, radii, and displacements are in world-space metres (Z-up).
Symmetry is disabled by default to preserve asymmetric architectural composition.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np


FALLOFF_TYPES = ("smooth", "sphere", "sharp", "linear", "constant")


def _as_verts(verts: np.ndarray) -> np.ndarray:
    arr = np.asarray(verts, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 3 or len(arr) == 0:
        raise ValueError("verts must be a non-empty (N, 3) array")
    if not np.isfinite(arr).all():
        raise ValueError("verts contains non-finite values")
    return arr.copy()


def _triangulate_faces(faces: list[tuple[int, ...]] | np.ndarray) -> np.ndarray:
    """Fan-triangulate polygon faces into an (M, 3) integer array."""
    tris: list[tuple[int, int, int]] = []
    for face in faces:
        n = len(face)
        if n < 3:
            continue
        v0 = int(face[0])
        for i in range(1, n - 1):
            tris.append((v0, int(face[i]), int(face[i + 1])))
    if not tris:
        return np.zeros((0, 3), dtype=np.int64)
    return np.asarray(tris, dtype=np.int64)


def compute_vertex_normals(verts: np.ndarray, faces: list[tuple[int, ...]] | np.ndarray) -> np.ndarray:
    """Compute area-weighted unit vertex normals for triangle or polygon meshes."""
    v = np.asarray(verts, dtype=np.float64)
    tris = _triangulate_faces(faces)
    normals = np.zeros_like(v)
    if len(tris) == 0:
        normals[:, 2] = 1.0
        return normals
    v0 = v[tris[:, 0]]
    v1 = v[tris[:, 1]]
    v2 = v[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(normals, tris[:, 0], fn)
    np.add.at(normals, tris[:, 1], fn)
    np.add.at(normals, tris[:, 2], fn)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    valid = lengths[:, 0] > 1e-12
    normals[valid] /= lengths[valid]
    normals[~valid] = np.array([0.0, 0.0, 1.0])
    return normals


def build_vertex_adjacency(num_verts: int, faces: list[tuple[int, ...]] | np.ndarray) -> list[np.ndarray]:
    """Build per-vertex unique neighbour index arrays."""
    sets: list[set[int]] = [set() for _ in range(num_verts)]
    for face in faces:
        n = len(face)
        for i in range(n):
            a = int(face[i])
            b = int(face[(i + 1) % n])
            if a != b:
                sets[a].add(b)
                sets[b].add(a)
    return [np.fromiter(s, dtype=np.int64) if s else np.empty(0, dtype=np.int64) for s in sets]


def compute_falloff(distances: np.ndarray, radius: float, falloff: str = "smooth") -> np.ndarray:
    """Evaluate brush falloff weights in [0, 1] for distances in metres."""
    if not math.isfinite(radius) or radius <= 0.0:
        raise ValueError("radius must be a finite positive metre value")
    if falloff not in FALLOFF_TYPES:
        raise ValueError(f"falloff must be one of {FALLOFF_TYPES}")
    d = np.clip(distances / radius, 0.0, 1.0)
    inside = distances < radius
    w = np.zeros_like(d, dtype=np.float64)
    t = d[inside]
    if falloff == "smooth":
        w[inside] = 1.0 - (3.0 * t * t - 2.0 * t * t * t)
    elif falloff == "sphere":
        w[inside] = np.sqrt(np.maximum(0.0, 1.0 - t * t))
    elif falloff == "sharp":
        w[inside] = (1.0 - t) ** 2
    elif falloff == "linear":
        w[inside] = 1.0 - t
    elif falloff == "constant":
        w[inside] = 1.0
    return w


def raycast_mesh(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    ray_origin: tuple[float, float, float] | np.ndarray,
    ray_dir: tuple[float, float, float] | np.ndarray,
    max_distance: float = 1e6,
) -> dict[str, Any] | None:
    """Vectorized Moller-Trumbore ray-mesh intersection returning closest hit."""
    v = np.asarray(verts, dtype=np.float64)
    tris = _triangulate_faces(faces)
    if len(tris) == 0:
        return None
    orig = np.asarray(ray_origin, dtype=np.float64)
    direction = np.asarray(ray_dir, dtype=np.float64)
    d_norm = float(np.linalg.norm(direction))
    if d_norm < 1e-12:
        raise ValueError("ray_dir must be non-zero")
    direction = direction / d_norm

    v0 = v[tris[:, 0]]
    v1 = v[tris[:, 1]]
    v2 = v[tris[:, 2]]
    e1 = v1 - v0
    e2 = v2 - v0

    h = np.cross(direction, e2)
    a = np.einsum("ij,ij->i", e1, h)
    valid = np.abs(a) > 1e-12
    if not np.any(valid):
        return None

    f = np.zeros_like(a)
    f[valid] = 1.0 / a[valid]
    s = orig - v0
    u = f * np.einsum("ij,ij->i", s, h)
    valid &= (u >= -1e-7) & (u <= 1.0 + 1e-7)
    if not np.any(valid):
        return None

    q = np.cross(s, e1)
    v_bary = f * np.einsum("ij,j->i", q, direction)
    valid &= (v_bary >= -1e-7) & (u + v_bary <= 1.0 + 1e-7)
    if not np.any(valid):
        return None

    t = f * np.einsum("ij,ij->i", e2, q)
    valid &= (t >= 1e-7) & (t <= max_distance)
    if not np.any(valid):
        return None

    idxs = np.nonzero(valid)[0]
    best_local = int(np.argmin(t[idxs]))
    tri_idx = int(idxs[best_local])
    hit_dist = float(t[tri_idx])
    hit_point = orig + direction * hit_dist
    fn = np.cross(e1[tri_idx], e2[tri_idx])
    fn_len = float(np.linalg.norm(fn))
    hit_normal = fn / fn_len if fn_len > 1e-12 else np.array([0.0, 0.0, 1.0])
    return {
        "point": hit_point,
        "normal": hit_normal,
        "triangle_index": tri_idx,
        "distance": hit_dist,
    }


def closest_point_on_surface(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    query_point: tuple[float, float, float] | np.ndarray,
) -> dict[str, Any]:
    """Find closest point on mesh vertices/triangles and estimate local surface normal."""
    v = np.asarray(verts, dtype=np.float64)
    q = np.asarray(query_point, dtype=np.float64)
    tris = _triangulate_faces(faces)
    if len(tris) == 0:
        d = np.linalg.norm(v - q, axis=1)
        idx = int(np.argmin(d))
        return {"point": v[idx].copy(), "normal": np.array([0.0, 0.0, 1.0]), "distance": float(d[idx]), "triangle_index": -1}

    # Exact closest point on each triangle (Ericson, Real-Time Collision Detection)
    a = v[tris[:, 0]]
    b = v[tris[:, 1]]
    c = v[tris[:, 2]]
    ab = b - a
    ac = c - a
    ap = q - a

    d1 = np.einsum("ij,ij->i", ab, ap)
    d2 = np.einsum("ij,ij->i", ac, ap)
    bp = q - b
    d3 = np.einsum("ij,ij->i", ab, bp)
    d4 = np.einsum("ij,ij->i", ac, bp)
    cp = q - c
    d5 = np.einsum("ij,ij->i", ab, cp)
    d6 = np.einsum("ij,ij->i", ac, cp)

    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4

    # Default: interior projection
    denom = va + vb + vc
    safe_denom = np.where(np.abs(denom) > 1e-12, denom, 1.0)
    v_w = vb / safe_denom
    w_w = vc / safe_denom
    closest = a + ab * v_w[:, None] + ac * w_w[:, None]

    # Region overrides
    m_a = (d1 <= 0.0) & (d2 <= 0.0)
    closest[m_a] = a[m_a]

    m_b = (d3 >= 0.0) & (d4 <= d3)
    closest[m_b] = b[m_b]

    m_ab = (vc <= 0.0) & (d1 >= 0.0) & (d3 <= 0.0) & ~m_a & ~m_b
    if np.any(m_ab):
        t_ab = d1[m_ab] / np.maximum(d1[m_ab] - d3[m_ab], 1e-12)
        closest[m_ab] = a[m_ab] + ab[m_ab] * t_ab[:, None]

    m_c = (d6 >= 0.0) & (d5 <= d6)
    closest[m_c] = c[m_c]

    m_ac = (vb <= 0.0) & (d2 >= 0.0) & (d6 <= 0.0) & ~m_a & ~m_c
    if np.any(m_ac):
        t_ac = d2[m_ac] / np.maximum(d2[m_ac] - d6[m_ac], 1e-12)
        closest[m_ac] = a[m_ac] + ac[m_ac] * t_ac[:, None]

    m_bc = (va <= 0.0) & ((d4 - d3) >= 0.0) & ((d5 - d6) >= 0.0) & ~m_b & ~m_c
    if np.any(m_bc):
        num = d4[m_bc] - d3[m_bc]
        den = num + (d5[m_bc] - d6[m_bc])
        t_bc = num / np.maximum(den, 1e-12)
        closest[m_bc] = b[m_bc] + (c[m_bc] - b[m_bc]) * t_bc[:, None]

    dists = np.linalg.norm(closest - q, axis=1)
    best = int(np.argmin(dists))
    fn = np.cross(ab[best], ac[best])
    fn_len = float(np.linalg.norm(fn))
    normal = fn / fn_len if fn_len > 1e-12 else np.array([0.0, 0.0, 1.0])
    return {
        "point": closest[best],
        "normal": normal,
        "distance": float(dists[best]),
        "triangle_index": best,
    }


def _prepare_mask(num_verts: int, mask: np.ndarray | None) -> np.ndarray:
    if mask is None:
        return np.zeros(num_verts, dtype=np.float64)
    arr = np.asarray(mask, dtype=np.float64)
    if arr.shape != (num_verts,):
        raise ValueError(f"mask shape {arr.shape} does not match vertex count {num_verts}")
    return np.clip(arr, 0.0, 1.0)


def mask_region(
    verts: np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    radius: float,
    value: float = 1.0,
    mode: str = "set",
    falloff: str = "constant",
    mask: np.ndarray | None = None,
) -> np.ndarray:
    """Create or update a vertex freeze mask in [0, 1] (1.0 = frozen)."""
    v = np.asarray(verts, dtype=np.float64)
    m = _prepare_mask(len(v), mask).copy()
    if mode == "invert":
        return 1.0 - m
    c = np.asarray(center, dtype=np.float64)
    w = compute_falloff(np.linalg.norm(v - c, axis=1), radius, falloff)
    if mode == "set":
        m = np.maximum(m, w * float(np.clip(value, 0.0, 1.0)))
    elif mode == "add":
        m = np.clip(m + w * float(value), 0.0, 1.0)
    elif mode == "clear":
        m = np.clip(m * (1.0 - w), 0.0, 1.0)
    else:
        raise ValueError("mode must be 'set', 'add', 'clear', or 'invert'")
    return m


def mask_by_height(
    verts: np.ndarray,
    z_min: float | None = None,
    z_max: float | None = None,
    value: float = 1.0,
    mask: np.ndarray | None = None,
) -> np.ndarray:
    """Freeze vertices within a world-space elevation band (e.g. ground contact)."""
    v = np.asarray(verts, dtype=np.float64)
    m = _prepare_mask(len(v), mask).copy()
    sel = np.ones(len(v), dtype=bool)
    if z_min is not None:
        sel &= v[:, 2] >= float(z_min)
    if z_max is not None:
        sel &= v[:, 2] <= float(z_max)
    m[sel] = np.maximum(m[sel], float(np.clip(value, 0.0, 1.0)))
    return m


def _symmetry_centers(center: np.ndarray, symmetry_axis: str | None) -> list[tuple[np.ndarray, np.ndarray]]:
    """Return list of (center, sign_multiplier) pairs; symmetry OFF by default."""
    pairs = [(center.copy(), np.ones(3, dtype=np.float64))]
    if not symmetry_axis:
        return pairs
    axis = symmetry_axis.upper()
    if axis == "X":
        mirror = center.copy()
        mirror[0] = -mirror[0]
        pairs.append((mirror, np.array([-1.0, 1.0, 1.0])))
    elif axis == "Y":
        mirror = center.copy()
        mirror[1] = -mirror[1]
        pairs.append((mirror, np.array([1.0, -1.0, 1.0])))
    else:
        raise ValueError("symmetry_axis must be None, 'X', or 'Y'")
    return pairs


def _finalize_op(before: np.ndarray, after: np.ndarray, mask_arr: np.ndarray, op_name: str) -> tuple[np.ndarray, dict[str, Any]]:
    frozen = mask_arr >= 1.0 - 1e-9
    if np.any(frozen):
        after[frozen] = before[frozen]
    disp = np.linalg.norm(after - before, axis=1)
    moved = int(np.count_nonzero(disp > 1e-9))
    max_disp = float(disp.max()) if len(disp) else 0.0
    max_frozen_drift = float(disp[frozen].max()) if np.any(frozen) else 0.0
    return after, {
        "op": op_name,
        "moved_vertices": moved,
        "frozen_vertices": int(np.count_nonzero(frozen)),
        "max_displacement_m": round(max_disp, 6),
        "max_frozen_drift_m": round(max_frozen_drift, 9),
    }


def brush_grab(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    delta: tuple[float, float, float] | np.ndarray,
    radius: float,
    falloff: str = "smooth",
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Translate vertices near center by an exact world-space metre delta."""
    before = _as_verts(verts)
    after = before.copy()
    m = _prepare_mask(len(before), mask)
    c_in = np.asarray(center, dtype=np.float64)
    d_in = np.asarray(delta, dtype=np.float64)
    for c, signs in _symmetry_centers(c_in, symmetry_axis):
        w = compute_falloff(np.linalg.norm(before - c, axis=1), radius, falloff) * (1.0 - m)
        after += w[:, None] * (d_in * signs)[None, :]
    return _finalize_op(before, after, m, "grab")


def brush_draw(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    radius: float,
    depth_m: float,
    direction: tuple[float, float, float] | np.ndarray | None = None,
    falloff: str = "smooth",
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Displace vertices along local average surface normal (or explicit world direction)."""
    before = _as_verts(verts)
    after = before.copy()
    m = _prepare_mask(len(before), mask)
    normals = compute_vertex_normals(before, faces)
    c_in = np.asarray(center, dtype=np.float64)
    dir_override = None
    if direction is not None:
        dv = np.asarray(direction, dtype=np.float64)
        dn = float(np.linalg.norm(dv))
        if dn < 1e-12:
            raise ValueError("direction must be non-zero")
        dir_override = dv / dn

    for c, signs in _symmetry_centers(c_in, symmetry_axis):
        w = compute_falloff(np.linalg.norm(before - c, axis=1), radius, falloff) * (1.0 - m)
        if dir_override is not None:
            avg_dir = dir_override * signs
        else:
            weighted_n = (normals * w[:, None]).sum(axis=0)
            n_len = float(np.linalg.norm(weighted_n))
            avg_dir = weighted_n / n_len if n_len > 1e-12 else np.array([0.0, 0.0, 1.0])
        after += (w * float(depth_m))[:, None] * avg_dir[None, :]
    return _finalize_op(before, after, m, "draw")


def brush_inflate(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    radius: float,
    amount_m: float,
    falloff: str = "smooth",
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Inflate (positive) or deflate (negative) vertices along their individual normals."""
    before = _as_verts(verts)
    after = before.copy()
    m = _prepare_mask(len(before), mask)
    normals = compute_vertex_normals(before, faces)
    c_in = np.asarray(center, dtype=np.float64)
    for c, _ in _symmetry_centers(c_in, symmetry_axis):
        w = compute_falloff(np.linalg.norm(before - c, axis=1), radius, falloff) * (1.0 - m)
        after += (w * float(amount_m))[:, None] * normals
    return _finalize_op(before, after, m, "inflate")


def brush_smooth(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    radius: float,
    strength: float = 0.5,
    iterations: int = 3,
    preserve_volume: bool = True,
    falloff: str = "smooth",
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Local Taubin (volume-preserving) or Laplacian smoothing inside brush radius."""
    if not 0.0 <= strength <= 1.0 or iterations < 1:
        raise ValueError("strength must be in [0, 1] and iterations >= 1")
    before = _as_verts(verts)
    after = before.copy()
    m = _prepare_mask(len(before), mask)
    adj = build_vertex_adjacency(len(before), faces)
    c_in = np.asarray(center, dtype=np.float64)

    total_w = np.zeros(len(before), dtype=np.float64)
    for c, _ in _symmetry_centers(c_in, symmetry_axis):
        total_w = np.maximum(total_w, compute_falloff(np.linalg.norm(before - c, axis=1), radius, falloff))
    total_w *= 1.0 - m
    active = np.nonzero(total_w > 1e-9)[0]

    lam = 0.5 * float(strength)
    mu = -0.53 * float(strength)
    steps = (lam, mu) if preserve_volume else (lam,)
    for _ in range(int(iterations)):
        for factor in steps:
            nxt = after.copy()
            for idx in active:
                nbrs = adj[idx]
                if len(nbrs) == 0:
                    continue
                avg = after[nbrs].mean(axis=0)
                nxt[idx] = after[idx] + factor * total_w[idx] * (avg - after[idx])
            after = nxt
    return _finalize_op(before, after, m, "smooth")


def brush_flatten(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    radius: float,
    strength: float = 0.8,
    plane_point: tuple[float, float, float] | np.ndarray | None = None,
    plane_normal: tuple[float, float, float] | np.ndarray | None = None,
    falloff: str = "smooth",
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Flatten affected region toward its local tangent plane or an explicit datum plane."""
    if not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be in [0, 1]")
    before = _as_verts(verts)
    after = before.copy()
    m = _prepare_mask(len(before), mask)
    normals = compute_vertex_normals(before, faces)
    c_in = np.asarray(center, dtype=np.float64)

    for c, signs in _symmetry_centers(c_in, symmetry_axis):
        w = compute_falloff(np.linalg.norm(before - c, axis=1), radius, falloff) * (1.0 - m)
        w_sum = float(w.sum())
        if w_sum <= 1e-12:
            continue
        p0 = (np.asarray(plane_point, dtype=np.float64) * signs) if plane_point is not None else (before * w[:, None]).sum(axis=0) / w_sum
        if plane_normal is not None:
            pn = np.asarray(plane_normal, dtype=np.float64) * signs
        else:
            pn = (normals * w[:, None]).sum(axis=0)
        pn_len = float(np.linalg.norm(pn))
        pn = pn / pn_len if pn_len > 1e-12 else np.array([0.0, 0.0, 1.0])
        signed_dist = np.einsum("ij,j->i", after - p0, pn)
        after -= (w * float(strength) * signed_dist)[:, None] * pn[None, :]
    return _finalize_op(before, after, m, "flatten")


def brush_pinch(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    radius: float,
    strength: float = 0.5,
    falloff: str = "smooth",
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Pull vertices toward brush center (positive) or push apart (negative)."""
    if not -1.0 <= strength <= 1.0:
        raise ValueError("strength must be in [-1, 1]")
    before = _as_verts(verts)
    after = before.copy()
    m = _prepare_mask(len(before), mask)
    c_in = np.asarray(center, dtype=np.float64)
    for c, _ in _symmetry_centers(c_in, symmetry_axis):
        w = compute_falloff(np.linalg.norm(before - c, axis=1), radius, falloff) * (1.0 - m)
        after += (w * float(strength))[:, None] * (c[None, :] - before)
    return _finalize_op(before, after, m, "pinch")


def brush_crease(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    center: tuple[float, float, float] | np.ndarray,
    radius: float,
    depth_m: float,
    pinch_strength: float = 0.35,
    direction: tuple[float, float, float] | np.ndarray | None = None,
    falloff: str = "sharp",
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Sharpen an architectural ridge or carve a fold crease via pinch + normal push."""
    mid, _ = brush_pinch(verts, faces, center, radius, strength=pinch_strength, falloff=falloff, mask=mask, symmetry_axis=symmetry_axis)
    after, _ = brush_draw(mid, faces, center, radius, depth_m=depth_m, direction=direction, falloff=falloff, mask=mask, symmetry_axis=symmetry_axis)
    before = _as_verts(verts)
    m = _prepare_mask(len(before), mask)
    return _finalize_op(before, after, m, "crease")


def resample_polyline(points: list[tuple[float, float, float]] | np.ndarray, step_m: float) -> np.ndarray:
    """Resample a 3D polyline at approximately uniform spacing in metres."""
    pts = np.asarray(points, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 3 or len(pts) < 2:
        raise ValueError("points must be an (K, 3) array with K >= 2")
    if step_m <= 0.0:
        raise ValueError("step_m must be positive")
    segs = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate(([0.0], np.cumsum(segs)))
    total = float(cum[-1])
    if total < 1e-9:
        return pts[:1].copy()
    n_samples = max(2, int(math.ceil(total / step_m)) + 1)
    targets = np.linspace(0.0, total, n_samples)
    out = np.empty((n_samples, 3), dtype=np.float64)
    for axis in range(3):
        out[:, axis] = np.interp(targets, cum, pts[:, axis])
    return out


def brush_stroke(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    points: list[tuple[float, float, float]] | np.ndarray,
    brush: str = "draw",
    radius: float = 2.0,
    spacing_ratio: float = 0.35,
    snap_to_surface: bool = True,
    mask: np.ndarray | None = None,
    symmetry_axis: str | None = None,
    **brush_kwargs: Any,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Apply a continuous architectural sculpt stroke along a 3D path."""
    before = _as_verts(verts)
    cur = before.copy()
    m = _prepare_mask(len(before), mask)
    step = max(0.05, float(radius) * float(spacing_ratio))
    samples = resample_polyline(points, step)
    if len(samples) == 0:
        return _finalize_op(before, cur, m, f"stroke:{brush}")

    # Scale per-dab displacement so cumulative stroke depth matches requested amplitude
    scale = 1.0 / max(1.0, 1.0 / max(float(spacing_ratio), 0.1))
    for i, pt in enumerate(samples):
        center = closest_point_on_surface(cur, faces, pt)["point"] if snap_to_surface else pt
        if brush == "draw":
            depth = float(brush_kwargs.get("depth_m", 0.5)) * scale
            cur, _ = brush_draw(
                cur, faces, center, radius, depth_m=depth,
                direction=brush_kwargs.get("direction"),
                falloff=brush_kwargs.get("falloff", "smooth"),
                mask=m, symmetry_axis=symmetry_axis,
            )
        elif brush == "inflate":
            amt = float(brush_kwargs.get("amount_m", 0.5)) * scale
            cur, _ = brush_inflate(
                cur, faces, center, radius, amount_m=amt,
                falloff=brush_kwargs.get("falloff", "smooth"),
                mask=m, symmetry_axis=symmetry_axis,
            )
        elif brush == "smooth":
            cur, _ = brush_smooth(
                cur, faces, center, radius,
                strength=float(brush_kwargs.get("strength", 0.4)),
                iterations=int(brush_kwargs.get("iterations", 1)),
                preserve_volume=bool(brush_kwargs.get("preserve_volume", True)),
                falloff=brush_kwargs.get("falloff", "smooth"),
                mask=m, symmetry_axis=symmetry_axis,
            )
        elif brush == "flatten":
            cur, _ = brush_flatten(
                cur, faces, center, radius,
                strength=float(brush_kwargs.get("strength", 0.5)),
                plane_point=brush_kwargs.get("plane_point"),
                plane_normal=brush_kwargs.get("plane_normal"),
                falloff=brush_kwargs.get("falloff", "smooth"),
                mask=m, symmetry_axis=symmetry_axis,
            )
        elif brush == "pinch":
            cur, _ = brush_pinch(
                cur, faces, center, radius,
                strength=float(brush_kwargs.get("strength", 0.25)) * scale,
                falloff=brush_kwargs.get("falloff", "smooth"),
                mask=m, symmetry_axis=symmetry_axis,
            )
        elif brush == "crease":
            depth = float(brush_kwargs.get("depth_m", 0.5)) * scale
            cur, _ = brush_crease(
                cur, faces, center, radius, depth_m=depth,
                pinch_strength=float(brush_kwargs.get("pinch_strength", 0.2)) * scale,
                direction=brush_kwargs.get("direction"),
                falloff=brush_kwargs.get("falloff", "sharp"),
                mask=m, symmetry_axis=symmetry_axis,
            )
        elif brush == "grab":
            if i + 1 < len(samples):
                seg_delta = samples[i + 1] - samples[i]
                cur, _ = brush_grab(
                    cur, faces, center, seg_delta, radius,
                    falloff=brush_kwargs.get("falloff", "smooth"),
                    mask=m, symmetry_axis=symmetry_axis,
                )
        else:
            raise ValueError(f"Unsupported stroke brush: {brush}")
    cur, summary = _finalize_op(before, cur, m, f"stroke:{brush}")
    summary["samples"] = len(samples)
    return cur, summary


def apply_sculpt_ops(
    verts: np.ndarray,
    faces: list[tuple[int, ...]] | np.ndarray,
    ops: list[dict[str, Any]],
    mask: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Batch-execute a sequence of architectural sculpt/mask operations."""
    before = _as_verts(verts)
    cur = before.copy()
    m = _prepare_mask(len(before), mask)
    step_logs: list[dict[str, Any]] = []

    for idx, raw in enumerate(ops):
        op = str(raw.get("op", "")).lower()
        sym = raw.get("symmetry_axis")
        if op == "mask_region":
            m = mask_region(
                cur, raw["center"], float(raw["radius"]),
                value=float(raw.get("value", 1.0)),
                mode=str(raw.get("mode", "set")),
                falloff=str(raw.get("falloff", "constant")),
                mask=m,
            )
            step_logs.append({"index": idx, "op": op, "frozen_vertices": int(np.count_nonzero(m >= 1.0 - 1e-9))})
        elif op == "mask_height":
            m = mask_by_height(
                cur, z_min=raw.get("z_min"), z_max=raw.get("z_max"),
                value=float(raw.get("value", 1.0)), mask=m,
            )
            step_logs.append({"index": idx, "op": op, "frozen_vertices": int(np.count_nonzero(m >= 1.0 - 1e-9))})
        elif op == "grab":
            cur, info = brush_grab(cur, faces, raw["center"], raw["delta"], float(raw["radius"]),
                                   falloff=raw.get("falloff", "smooth"), mask=m, symmetry_axis=sym)
            step_logs.append({"index": idx, **info})
        elif op == "draw":
            cur, info = brush_draw(cur, faces, raw["center"], float(raw["radius"]), float(raw["depth_m"]),
                                   direction=raw.get("direction"), falloff=raw.get("falloff", "smooth"),
                                   mask=m, symmetry_axis=sym)
            step_logs.append({"index": idx, **info})
        elif op == "inflate":
            cur, info = brush_inflate(cur, faces, raw["center"], float(raw["radius"]), float(raw["amount_m"]),
                                      falloff=raw.get("falloff", "smooth"), mask=m, symmetry_axis=sym)
            step_logs.append({"index": idx, **info})
        elif op == "smooth":
            cur, info = brush_smooth(cur, faces, raw["center"], float(raw["radius"]),
                                     strength=float(raw.get("strength", 0.5)),
                                     iterations=int(raw.get("iterations", 3)),
                                     preserve_volume=bool(raw.get("preserve_volume", True)),
                                     falloff=raw.get("falloff", "smooth"), mask=m, symmetry_axis=sym)
            step_logs.append({"index": idx, **info})
        elif op == "flatten":
            cur, info = brush_flatten(cur, faces, raw["center"], float(raw["radius"]),
                                      strength=float(raw.get("strength", 0.8)),
                                      plane_point=raw.get("plane_point"), plane_normal=raw.get("plane_normal"),
                                      falloff=raw.get("falloff", "smooth"), mask=m, symmetry_axis=sym)
            step_logs.append({"index": idx, **info})
        elif op == "pinch":
            cur, info = brush_pinch(cur, faces, raw["center"], float(raw["radius"]),
                                    strength=float(raw.get("strength", 0.5)),
                                    falloff=raw.get("falloff", "smooth"), mask=m, symmetry_axis=sym)
            step_logs.append({"index": idx, **info})
        elif op == "crease":
            cur, info = brush_crease(cur, faces, raw["center"], float(raw["radius"]), float(raw["depth_m"]),
                                     pinch_strength=float(raw.get("pinch_strength", 0.35)),
                                     direction=raw.get("direction"), falloff=raw.get("falloff", "sharp"),
                                     mask=m, symmetry_axis=sym)
            step_logs.append({"index": idx, **info})
        elif op == "stroke":
            extra = {k: v for k, v in raw.items() if k not in {"op", "points", "brush", "radius", "spacing_ratio", "snap_to_surface", "symmetry_axis"}}
            cur, info = brush_stroke(cur, faces, raw["points"], brush=str(raw.get("brush", "draw")),
                                     radius=float(raw.get("radius", 2.0)),
                                     spacing_ratio=float(raw.get("spacing_ratio", 0.35)),
                                     snap_to_surface=bool(raw.get("snap_to_surface", True)),
                                     mask=m, symmetry_axis=sym, **extra)
            step_logs.append({"index": idx, **info})
        else:
            raise ValueError(f"Unsupported sculpt operation: {op!r}")

    cur, overall = _finalize_op(before, cur, m, "batch")
    overall["steps"] = step_logs
    return cur, m, overall
