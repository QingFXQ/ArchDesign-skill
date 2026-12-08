"""Reusable architectural geometry & QA primitives (pure Python + NumPy).

Clean-room / adapted architectural geometry utilities inspired by:
- CraftBot (https://github.com/lukapiskorec/craftbot, MIT License, Copyright (c) 2026 Luka Piskorec)
  Specifically: planes.py (member end-inset), ruled.py (bilinear ruled surface & quad flatness),
  geometry2d.py (convex wall decomposition & modular stud positions), and SAT contact/overlap checks.

Designed for ArchDesign-skill (MIT License) to run headlessly without bpy.
Units: metres (m).
"""
# MIT License
#
# Copyright (c) 2026 Luka Piskorec
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

from __future__ import annotations

import heapq
import math
from operator import index
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import numpy as np

EPS = 1e-6


def verify_egress_dijkstra(walkable_mask, exits_rc, res_m=0.5, limit_m=30.0):
    """Measure shortest paths to any exit over eight neighbours of a metre grid.

    Every walkable cell is checked. Blocked cells return NaN, and unreachable
    walkable cells return infinity and cause failure.
    """
    if not math.isfinite(res_m) or res_m <= 0 or not math.isfinite(limit_m) or limit_m < 0:
        raise ValueError("Raster resolution must be positive and the travel limit nonnegative")
    walkable = np.asarray(walkable_mask, dtype=bool)
    if walkable.ndim != 2 or not walkable.any():
        raise ValueError("Provide a two-dimensional mask with walkable cells")
    nrows, ncols = walkable.shape
    distances = np.where(walkable, np.inf, np.nan)
    queue = []
    for r, c in exits_rc:
        r, c = index(r), index(c)
        if not (0 <= r < nrows and 0 <= c < ncols and walkable[r, c]):
            raise ValueError(f"Exit {(r, c)} is outside the walkable mask")
        if distances[r, c] != 0:
            distances[r, c] = 0
            heapq.heappush(queue, (0, r, c))

    moves = [(dr, dc, res_m * math.hypot(dr, dc))
             for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc]
    while queue:
        distance, r, c = heapq.heappop(queue)
        if distance > distances[r, c]:
            continue
        for dr, dc, step in moves:
            nr, nc = r + dr, c + dc
            if not (0 <= nr < nrows and 0 <= nc < ncols and walkable[nr, nc]):
                continue
            if dr and dc and not (walkable[nr, c] and walkable[r, nc]):
                continue
            candidate = distance + step
            if candidate < distances[nr, nc]:
                distances[nr, nc] = candidate
                heapq.heappush(queue, (candidate, nr, nc))

    travel = distances[walkable]
    maximum = float(travel.max())
    p95_index = math.ceil(0.95 * travel.size) - 1
    return {
        "max_travel_m": maximum,
        "p95_travel_m": float(np.partition(travel, p95_index)[p95_index]),
        "mean_travel_m": float(travel.mean()),
        "limit_m": float(limit_m),
        "passed": maximum <= limit_m + 1e-9,
        "unreachable_cells": int(np.isinf(travel).sum()),
        "distance_field_m": distances,
    }


def _polygon_raster(ring, x, y, half_cell):
    """Ray-cast cell centres and mark cells whose interiors meet a ring edge."""
    ring = np.asarray(ring, dtype=float)
    if ring.ndim != 2 or ring.shape[1] != 2 or len(ring) < 3 or not np.isfinite(ring).all():
        raise ValueError("Provide finite XY polygon rings with at least three points")
    grid_shape = (y.size, x.size)
    inside = np.zeros(grid_shape, dtype=bool)
    crossed = np.zeros(grid_shape, dtype=bool)
    # Shrink the test box slightly so a grid-aligned wall edge can lie on a cell border.
    half = half_cell * (1 - 1e-9)
    for (x0, y0), (x1, y1) in zip(ring, np.roll(ring, -1, axis=0)):
        dx, dy = x1 - x0, y1 - y0
        if dy != 0:
            inside ^= ((y0 > y) != (y1 > y)) & (x < x0 + (y - y0) * dx / dy)
        # Separating axes for a segment and an axis-aligned cell.
        if dx or dy:
            x_near = (x + half > min(x0, x1)) & (x - half < max(x0, x1))
            y_near = (y + half > min(y0, y1)) & (y - half < max(y0, y1))
            crossed |= x_near & y_near & (
                np.abs((x - x0) * dy - (y - y0) * dx) < half * (abs(dx) + abs(dy))
            )
    return inside, crossed


def verify_egress_floor(floor_xy, blocked_polygons, exits_xy, *, limit_m, res_m=0.5):
    """Rasterize metre XY rings, then measure travel from the exit cells.

    Rows increase along +Y, columns along +X. The origin is the lower-left
    cell corner. Put exit points on the walkable side of the opening.
    """
    if not np.isfinite(res_m) or res_m <= 0:
        raise ValueError("Raster resolution must be positive")
    floor = np.asarray(floor_xy, dtype=float)
    if floor.ndim != 2 or floor.shape[1] != 2 or len(floor) < 3 or not np.isfinite(floor).all():
        raise ValueError("Provide a finite floor XY ring with at least three points")
    origin = floor.min(axis=0)
    nx, ny = np.ceil((floor.max(axis=0) - origin) / res_m).astype(int)
    x = origin[0] + (np.arange(nx)[None, :] + 0.5) * res_m
    y = origin[1] + (np.arange(ny)[:, None] + 0.5) * res_m
    inside, crossed = _polygon_raster(floor, x, y, res_m / 2)
    walkable = inside & ~crossed
    for polygon in blocked_polygons:
        inside, crossed = _polygon_raster(polygon, x, y, res_m / 2)
        walkable &= ~(inside | crossed)
    exits_rc = []
    for ex, ey in exits_xy:
        adjacent = (np.abs(x - ex) <= res_m / 2 + 1e-9) & (np.abs(y - ey) <= res_m / 2 + 1e-9)
        cells = np.argwhere(adjacent & walkable)
        if not len(cells):
            raise ValueError(f"Exit {(ex, ey)} has no walkable cell. Refine the grid or check the opening.")
        exits_rc.extend(map(tuple, cells))
    return {
        **verify_egress_dijkstra(walkable, exits_rc, res_m=res_m, limit_m=limit_m),
        "walkable_mask": walkable,
        "origin_xy_m": tuple(map(float, origin)),
        "res_m": res_m,
    }


# ---------------------------------------------------------------------------
# 1. Half-space clipping & 2D architectural layout (from CraftBot geometry2d.py)
# ---------------------------------------------------------------------------

def signed_area_2d(poly: Sequence[Tuple[float, float]]) -> float:
    n = len(poly)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return 0.5 * s


def clip_polygon_halfplane(
    poly: Sequence[Tuple[float, float]],
    origin: Tuple[float, float],
    normal: Tuple[float, float],
) -> List[Tuple[float, float]]:
    """Sutherland-Hodgman clip keeping points with (q - origin) . normal >= 0."""
    if not poly:
        return []
    ox, oy = origin
    nx, ny = normal

    def val(p: Tuple[float, float]) -> float:
        return (p[0] - ox) * nx + (p[1] - oy) * ny

    out: List[Tuple[float, float]] = []
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        va, vb = (0.0 if abs(v) <= EPS else v for v in (val(a), val(b)))
        if va >= 0:
            out.append(a)
        if va * vb < 0:
            denom = va - vb
            if abs(denom) > 1e-12:
                t = va / denom
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return out


def member_positions(
    a0: float,
    a1: float,
    spacing: float,
    thick: float,
    grid0: Optional[float] = None,
) -> List[float]:
    """Centre positions of framing members across [a0, a1] flush at ends and aligned to grid0."""
    if not all(math.isfinite(x) for x in (a0, a1, spacing, thick)) or spacing <= 0 or thick <= 0 or a1 <= a0:
        raise ValueError("Require a finite increasing span and positive spacing and member thickness")
    if grid0 is not None and not math.isfinite(grid0):
        raise ValueError("Grid origin must be finite")
    first = a0 + 0.5 * thick
    last = a1 - 0.5 * thick
    if last <= first + EPS:
        return [0.5 * (a0 + a1)]
    g0 = a0 if grid0 is None else grid0
    out = [first]
    k = math.ceil((first + thick - g0 - EPS) / spacing)
    while g0 + k * spacing < last - thick + EPS:
        out.append(g0 + k * spacing)
        k += 1
    out.append(last)
    return out


def wall_pieces_convex(
    poly_uz: Sequence[Tuple[float, float]],
    openings: Sequence[Tuple[float, float, float, float]],
) -> List[List[Tuple[float, float]]]:
    """Decompose a convex wall polygon (u, z) with rectangular openings (u0, u1, z0, z1)
    into non-overlapping convex piers, sills, spandrels, and lintels for exact SAT QA."""
    cols: dict[Tuple[float, float], List[Tuple[float, float]]] = {}
    for u0, u1, z0, z1 in openings:
        if not all(math.isfinite(x) for x in (u0, u1, z0, z1)) or u1 <= u0 or z1 <= z0:
            raise ValueError("Opening bounds must be finite and strictly increasing")
        cols.setdefault((u0, u1), []).append((z0, z1))
    keys = sorted(cols)
    for (a0, a1), (b0, b1) in zip(keys, keys[1:]):
        if a1 > b0 + EPS:
            raise ValueError(f"Overlapping opening columns: {(a0, a1)} vs {(b0, b1)}")

    pieces: List[List[Tuple[float, float]]] = []
    cur: Optional[float] = None
    for u0, u1 in keys:
        left = list(poly_uz) if cur is None else clip_polygon_halfplane(poly_uz, (cur, 0.0), (1.0, 0.0))
        pieces.append(clip_polygon_halfplane(left, (u0, 0.0), (-1.0, 0.0)))
        col = clip_polygon_halfplane(
            clip_polygon_halfplane(poly_uz, (u0, 0.0), (1.0, 0.0)),
            (u1, 0.0),
            (-1.0, 0.0),
        )
        zc: Optional[float] = None
        for z0, z1 in sorted(cols[(u0, u1)]):
            if zc is not None and z0 < zc:
                raise ValueError(f"Overlapping openings in column {(u0, u1)}")
            part = col if zc is None else clip_polygon_halfplane(col, (0.0, zc), (0.0, 1.0))
            pieces.append(clip_polygon_halfplane(part, (0.0, z0), (0.0, -1.0)))
            zc = z1
        pieces.append(clip_polygon_halfplane(col, (0.0, zc), (0.0, 1.0)))
        cur = u1
    pieces.append(list(poly_uz) if cur is None else clip_polygon_halfplane(poly_uz, (cur, 0.0), (1.0, 0.0)))
    return [p for p in pieces if len(p) >= 3 and abs(signed_area_2d(p)) > EPS]


# ---------------------------------------------------------------------------
# 2. Sloped member end-inset calculation (from CraftBot planes.py)
# ---------------------------------------------------------------------------

def unit_vector(value, label):
    """Normalize without mutating an input array."""
    vector = np.asarray(value, dtype=float)
    length = float(np.linalg.norm(vector))
    if not math.isfinite(length) or length < EPS:
        raise ValueError(f"{label} must be finite and nonzero")
    return vector / length


def member_end_inset(
    p0: Sequence[float],
    p1: Sequence[float],
    width: float,
    depth: float,
    width_dir: Sequence[float],
    bearing_normal: Sequence[float],
) -> float:
    """Compute exact end-inset distance along member axis so a flat-cut rectangular
    member (width x depth) never pierces an inclined bearing plane with inward normal."""
    if not all(math.isfinite(x) and x > 0 for x in (width, depth)):
        raise ValueError("Width and depth must be finite and positive")
    axis = unit_vector(np.subtract(p1, p0, dtype=float), "Member axis")
    w = unit_vector(width_dir, "Width direction")
    d = unit_vector(np.cross(axis, w), "Section depth direction")
    w = np.cross(d, axis)
    n = unit_vector(bearing_normal, "Bearing normal")
    denom = abs(float(np.dot(axis, n)))
    if denom < 1e-6:
        raise ValueError("Member axis is nearly parallel to bearing plane")
    return (abs(float(np.dot(w, n))) * width * 0.5 + abs(float(np.dot(d, n))) * depth * 0.5) / denom


# ---------------------------------------------------------------------------
# 3. Bilinear ruled surface & panel planarity residual (from CraftBot ruled.py)
# ---------------------------------------------------------------------------

class RuledSurface:
    """Bilinear ruled surface between A0->A1 (u=0) and B0->B1 (u=1)."""

    def __init__(
        self,
        a0: Sequence[float],
        a1: Sequence[float],
        b0: Sequence[float],
        b1: Sequence[float],
        out: Sequence[float] = (0.0, 0.0, 1.0),
    ):
        self.a0 = np.asarray(a0, dtype=float)
        self.a1 = np.asarray(a1, dtype=float)
        self.b0 = np.asarray(b0, dtype=float)
        self.b1 = np.asarray(b1, dtype=float)
        self.out = unit_vector(out, "Preferred surface normal")

    def point(self, t: float, u: float) -> np.ndarray:
        pa = (1.0 - t) * self.a0 + t * self.a1
        pb = (1.0 - t) * self.b0 + t * self.b1
        return (1.0 - u) * pa + u * pb

    def normal(self, t: float, u: float) -> np.ndarray:
        dt = (1.0 - u) * (self.a1 - self.a0) + u * (self.b1 - self.b0)
        du = ((1.0 - t) * self.b0 + t * self.b1) - ((1.0 - t) * self.a0 + t * self.a1)
        n = unit_vector(np.cross(dt, du), "Surface normal")
        return -n if float(np.dot(n, self.out)) < 0.0 else n

    def quad_frame_residual(self, t0: float, t1: float, u0: float, u1: float) -> dict:
        """Compute the midplane frame and max corner residual (m) for panel [t0,t1]x[u0,u1]."""
        corners = [
            self.point(t0, u0),
            self.point(t1, u0),
            self.point(t1, u1),
            self.point(t0, u1),
        ]
        center = sum(corners) * 0.25
        e1 = unit_vector((corners[1] + corners[2]) - (corners[0] + corners[3]), "Panel width")
        e2r = (corners[2] + corners[3]) - (corners[0] + corners[1])
        e2r /= np.linalg.norm(e2r)
        n = unit_vector(np.cross(e1, e2r), "Panel normal")
        if float(np.dot(n, self.normal(0.5 * (t0 + t1), 0.5 * (u0 + u1)))) < 0.0:
            n = -n
        residual = max(abs(float(np.dot(q - center, n))) for q in corners)
        return {
            "center": center.tolist(),
            "normal": n.tolist(),
            "out_of_plane_residual_m": residual,
            "corners": [c.tolist() for c in corners],
        }


# ---------------------------------------------------------------------------
# 4. Oriented Box SAT check: interpenetration vs contact vs effective bearing
# ---------------------------------------------------------------------------

@dataclass
class OrientedBox:
    """Convex oriented bounding box representing an architectural member."""
    name: str
    center: np.ndarray          # (3,)
    axes: np.ndarray            # (3, 3) rows are unit local X, Y, Z axes
    half_extents: np.ndarray    # (3,) half-lengths along local X, Y, Z
    role: str = "member"        # e.g. 'foundation', 'column', 'beam', 'slab', 'cladding'

    def __post_init__(self):
        self.center = np.asarray(self.center, dtype=float)
        self.axes = np.asarray(self.axes, dtype=float)
        self.half_extents = np.asarray(self.half_extents, dtype=float)
        if (self.center.shape != (3,) or not np.isfinite(self.center).all()
            or self.axes.shape != (3, 3) or not np.allclose(self.axes @ self.axes.T, np.eye(3), rtol=0, atol=1e-6)
            or self.half_extents.shape != (3,) or not np.isfinite(self.half_extents).all()
            or np.any(self.half_extents <= 0)):
            raise ValueError("Supply a finite center, orthonormal axes and positive half extents")

    def corners(self) -> np.ndarray:
        signs = np.array(
            [[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)],
            dtype=float,
        )
        return self.center + (signs * self.half_extents) @ self.axes


def bearing_face_xy(box, direction):
    """Find a true box face parallel to the SAT plane, facing the other box."""
    match = box.axes @ direction
    i = int(np.argmax(np.abs(match)))
    if abs(match[i]) < 1.0 - EPS:
        return []
    center = box.center + math.copysign(box.half_extents[i], match[i]) * box.axes[i]
    j, k = (axis for axis in range(3) if axis != i)
    edge_a = box.axes[j] * box.half_extents[j]
    edge_b = box.axes[k] * box.half_extents[k]
    ring = [tuple((center + a * edge_a + b * edge_b)[:2])
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return ring if signed_area_2d(ring) > 0 else ring[::-1]


def minimum_bearing_width(box_a, box_b, axis):
    """Minimum XY width of the intersection of the two facing support polygons."""
    if np.dot(box_b.center - box_a.center, axis) < 0:
        axis = -axis
    ring = bearing_face_xy(box_a, axis)
    clip = bearing_face_xy(box_b, -axis)
    if not ring or not clip:
        return 0.0
    for a, b in zip(clip, clip[1:] + clip[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        ring = clip_polygon_halfplane(ring, a, (-dy / length, dx / length))
    if signed_area_2d(ring) <= EPS * EPS:
        return 0.0
    widths = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length > EPS:
            projections = [(-dy * x + dx * y) / length for x, y in ring]
            widths.append(max(projections) - min(projections))
    return min(widths, default=0.0)


def sat_box_relation(
    box_a: OrientedBox,
    box_b: OrientedBox,
    penetration_tol_m: float = 0.001,
    contact_tol_m: float = 0.003,
    min_bearing_overlap_m: float = 0.05,
) -> dict:
    """Exact 15-axis Separating Axis Theorem (SAT) check for two oriented boxes.

    Classifies pair into:
    - 'interpenetration': penetration depth > penetration_tol_m (illegal collision unless intentional lap)
    - 'effective_bearing': touching within contact_tol_m, primarily vertical normal, and horizontal overlap >= min_bearing_overlap_m
    - 'surface_contact_only': touching within contact_tol_m but insufficient bearing overlap or purely lateral contact
    - 'separated': gap > contact_tol_m (floating if no other contact exists)
    """
    if not all(math.isfinite(x) and x >= 0 for x in (penetration_tol_m, contact_tol_m, min_bearing_overlap_m)):
        raise ValueError("Contact tolerances must be finite and nonnegative")
    ca = box_a.corners()
    cb = box_b.corners()

    candidate_axes: List[np.ndarray] = []
    for i in range(3):
        candidate_axes.append(box_a.axes[i])
        candidate_axes.append(box_b.axes[i])
    for i in range(3):
        for j in range(3):
            cross = np.cross(box_a.axes[i], box_b.axes[j])
            norm = float(np.linalg.norm(cross))
            if norm > 1e-8:
                candidate_axes.append(cross / norm)

    # Signed separation: > 0 means separated gap, < 0 means penetration depth
    max_sep = -math.inf
    best_axis = candidate_axes[0]
    for axis in candidate_axes:
        proj_a = ca @ axis
        proj_b = cb @ axis
        sep = max(float(proj_b.min() - proj_a.max()), float(proj_a.min() - proj_b.max()))
        if sep > max_sep:
            max_sep = sep
            best_axis = axis

    if max_sep > contact_tol_m:
        status = "separated"
    elif max_sep < -penetration_tol_m:
        status = "interpenetration"
    else:
        # Touching within [-penetration_tol_m, +contact_tol_m].
        # Distinguish vertical bearing vs mere lateral touch (CraftBot structural-logic principle).
        vertical_alignment = abs(float(best_axis[2]))
        width = minimum_bearing_width(box_a, box_b, best_axis) if vertical_alignment >= 0.85 else 0.0
        if width > 0.0 and width >= min_bearing_overlap_m:
            status = "effective_bearing"
        else:
            status = "surface_contact_only"

    return {
        "pair": [box_a.name, box_b.name],
        "status": status,
        "signed_separation_m": round(float(max_sep), 6),
        "separation_axis": [round(float(v), 4) for v in best_axis],
    }
