"""Optional mathematical helpers for building schemes. Coordinates are in metres."""
from __future__ import annotations

import math
from operator import index

import numpy as np

from arch_geom_helpers import clip_polygon_halfplane


def _scipy():
    try:
        import scipy
    except ImportError as exc:
        raise ImportError("This solver requires optional SciPy. Install it with python -m pip install scipy.") from exc
    return scipy


def _quadratic_moment(geometry, anchor):
    """Integrate squared distance to an anchor over a polygon and its holes."""
    if geometry.is_empty:
        return 0.0
    if geometry.geom_type in ("MultiPolygon", "GeometryCollection"):
        return sum(_quadratic_moment(part, anchor) for part in geometry.geoms)
    if geometry.geom_type != "Polygon":
        return 0.0

    def ring_moment(ring):
        xy = np.asarray(ring.coords)[:, :2] - anchor
        a, b = xy[:-1], xy[1:]
        cross = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        return abs(np.sum(cross * (a * a + a * b + b * b).sum(axis=1))) / 12

    return ring_moment(geometry.exterior) - sum(ring_moment(hole) for hole in geometry.interiors)


def solve_laguerre_power_diagram(site_pts, anchors, target_areas, cell_area, temperature=4.0, *,
                                 site_polygon=None):
    """Balance power cells with BFGS. Supply a Shapely polygon or an XY ring for exact site bounds.

    Without a site polygon, use the union of square cells centred at the samples.
    Targets must sum to the area of that polygon or union.
    """
    scipy = _scipy()
    try:
        from shapely.affinity import translate
        from shapely.geometry import Polygon, box
        from shapely.ops import unary_union
    except ImportError as exc:
        raise ImportError("Vector power cells require optional Shapely.") from exc

    samples, anchors = (np.asarray(a, dtype=float) for a in (site_pts, anchors))
    targets = np.asarray(target_areas, dtype=float)
    if any(a.ndim != 2 or a.shape[1] != 2 or not len(a) or not np.isfinite(a).all()
           for a in (samples, anchors)):
        raise ValueError("Provide finite XY samples and anchors")
    if len(np.unique(anchors, axis=0)) != len(anchors):
        raise ValueError("Power-cell anchors must be distinct")
    if targets.shape != (len(anchors),) or not np.isfinite(targets).all() or (targets <= 0).any():
        raise ValueError("Provide one positive target area per anchor")
    if not all(math.isfinite(x) and x > 0 for x in (cell_area, temperature)):
        raise ValueError("Sample cell area and smoothing temperature must be positive")
    if site_polygon is None:
        h = math.sqrt(cell_area) / 2
        site = unary_union([box(x - h, y - h, x + h, y + h) for x, y in samples])
    else:
        site = site_polygon if hasattr(site_polygon, "geom_type") else Polygon(site_polygon)
    if site.geom_type not in ("Polygon", "MultiPolygon") or not site.is_valid or site.area <= 0:
        raise ValueError("Provide a valid polygonal site")
    if not math.isclose(targets.sum(), site.area, rel_tol=1e-8, abs_tol=1e-8):
        raise ValueError(f"Target areas must sum to the site area of {site.area:g} m²")

    # Work in local coordinates to avoid loss of precision on georeferenced sites.
    x0, y0, x1, y1 = site.bounds
    local_site = translate(site, xoff=-x0, yoff=-y0)
    bounds = [(0, 0), (x1 - x0, 0), (x1 - x0, y1 - y0), (0, y1 - y0)]
    anchors = anchors - [x0, y0]
    costs = ((samples[:, None, :] - [x0, y0] - anchors) ** 2).sum(axis=2)
    weights = np.zeros(len(anchors))

    def cells_for(w):
        cells = []
        for i, anchor in enumerate(anchors):
            outline = bounds
            for j, other in enumerate(anchors):
                if i == j:
                    continue
                direction = other - anchor
                length = np.linalg.norm(direction)
                unit = direction / length
                boundary = (anchor + other) / 2 + (w[i] - w[j]) / (2 * length) * unit
                outline = clip_polygon_halfplane(outline, boundary, -unit)
                if not outline:
                    break
            cell = local_site.intersection(Polygon(outline)) if len(outline) >= 3 else Polygon()
            if cell.geom_type == "GeometryCollection":
                cell = unary_union([part for part in cell.geoms if part.geom_type in ("Polygon", "MultiPolygon")])
            cells.append(cell)
        return cells

    if len(anchors) > 1:
        def sample_objective(free_weights):
            w = np.r_[free_weights, 0.0]
            scaled = (w - costs) / temperature
            normalizer = scipy.special.logsumexp(scaled, axis=1)
            membership = np.exp(scaled - normalizer[:, None]).mean(axis=0)
            fractions = targets / site.area
            return temperature * normalizer.mean() - w @ fractions, (membership - fractions)[:-1]

        def vector_objective(free_weights):
            w = np.r_[free_weights, 0.0]
            cells = cells_for(w)
            errors = np.array([c.area for c in cells]) - targets
            moments = sum(_quadratic_moment(cell, anchor) for cell, anchor in zip(cells, anchors))
            return (w @ errors - moments) / site.area, errors[:-1] / site.area

        warm = scipy.optimize.minimize(sample_objective, weights[:-1], method="BFGS", jac=True)
        refined = scipy.optimize.minimize(vector_objective, warm.x, method="BFGS", jac=True,
                                          options={"gtol": 1e-9})
        weights[:-1] = refined.x

    cells = cells_for(weights)
    actual = np.array([cell.area for cell in cells])
    errors = actual - targets
    labels = np.argmin(costs - weights, axis=1)
    return {
        "success": bool(np.max(np.abs(errors)) <= max(site.length * 1e-6, site.area * 1e-7)),
        "weights": weights,
        "polygons": [translate(cell, xoff=x0, yoff=y0) for cell in cells],
        "actual_areas": actual,
        "area_error": errors,
        "sample_labels": labels,
        "sample_areas": np.bincount(labels, minlength=len(anchors)) * cell_area,
    }


def optimize_hotel_typical_floor(side_bays, min_deluxe_ratio=0.2, *, standard_bays=2,
                                 deluxe_bays=3, module_m=1.8, min_rooms=1):
    """Pack two room types into uninterrupted frontage runs, maximizing room count."""
    optimize = _scipy().optimize
    capacities = [index(n) for n in np.atleast_1d(side_bays)]
    standard_bays, deluxe_bays, min_rooms = map(index, (standard_bays, deluxe_bays, min_rooms))
    if not capacities or min(*capacities, standard_bays, deluxe_bays, min_rooms) <= 0:
        raise ValueError("Frontage, room modules and minimum room count must be positive integers")
    if not math.isfinite(module_m) or module_m <= 0 or not 0 <= min_deluxe_ratio <= 1:
        raise ValueError("Require a positive metre module and a deluxe ratio from zero to one")

    n = len(capacities)
    room_widths = (standard_bays, deluxe_bays)
    matrix = np.zeros((n + 2, 2 * n))
    for side in range(n):
        matrix[side, 2 * side:2 * side + 2] = room_widths
    matrix[n] = np.tile((-min_deluxe_ratio, 1.0 - min_deluxe_ratio), n)
    matrix[n + 1] = 1
    # A whole additional room takes precedence over any tie in occupied modules.
    c = -(sum(capacities) + 1 + np.tile(room_widths, n))
    result = optimize.milp(c, integrality=np.ones(2 * n), bounds=optimize.Bounds(0, np.inf),
                           constraints=optimize.LinearConstraint(
                               matrix, [*np.zeros(n), 0, min_rooms], [*capacities, np.inf, np.inf]))
    if not result.success:
        return {"success": False, "rooms": [], "message": result.message}

    counts = np.rint(result.x).astype(int).reshape(-1, 2)
    rooms = []
    for side, quantities in enumerate(counts):
        start = 0
        for name, quantity, width in zip(("standard", "deluxe"), quantities, room_widths):
            for _ in range(quantity):
                rooms.append({"side": side, "room_type": name, "start_bay": start,
                              "end_bay": start + width, "start_m": start * module_m,
                              "frontage_m": width * module_m})
                start += width
    return {"success": True, "rooms": rooms, "standard_count": int(counts[:, 0].sum()),
            "deluxe_count": int(counts[:, 1].sum()), "deluxe_ratio": counts[:, 1].sum() / len(rooms)}


def optimize_library_acoustic_daylight(daylight, function_counts, acoustic_levels, *,
                                       min_daylight=None, max_daylight=None, allowed_masks=None,
                                       daylight_weights=None, max_acoustic_step=1):
    """Assign a function to each finite cell subject to quotas, light and acoustic constraints."""
    scipy = _scipy()
    optimize = scipy.optimize
    light = np.asarray(daylight, dtype=float)
    names = list(function_counts)
    counts = np.array([index(function_counts[name]) for name in names])
    if light.ndim != 2 or not names or (counts < 0).any():
        raise ValueError("Provide a 2D daylight grid and nonnegative function quotas")
    valid = np.isfinite(light)
    coords = np.argwhere(valid)
    n, k = len(coords), len(names)
    if not n or counts.sum() != n:
        raise ValueError("Function quotas must allocate every finite daylight cell")
    if set(acoustic_levels) != set(names) or index(max_acoustic_step) < 0:
        raise ValueError("Provide one acoustic grade per function and a nonnegative step")
    grades = np.array([index(acoustic_levels[name]) for name in names])
    placement = np.ones((n, k), dtype=bool)
    for j, name in enumerate(names):
        values = light[valid]
        placement[:, j] &= values >= (min_daylight or {}).get(name, -np.inf)
        placement[:, j] &= values <= (max_daylight or {}).get(name, np.inf)
        if name in (allowed_masks or {}):
            mask = np.asarray(allowed_masks[name], dtype=bool)
            if mask.shape != light.shape:
                raise ValueError(f"Allowed mask for {name} must match the daylight grid")
            placement[:, j] &= mask[valid]

    cell_ids = {tuple(rc): i for i, rc in enumerate(coords)}
    neighbors = [(i, cell_ids[other]) for i, (r, c) in enumerate(coords)
                 for other in ((r + 1, c), (r, c + 1)) if other in cell_ids]
    rows = scipy.sparse.lil_matrix((n + k + len(neighbors), n * k))
    for i in range(n):
        rows[i, i * k:(i + 1) * k] = 1
    for j in range(k):
        rows[n + j, j::k] = 1
    for row, (a, b) in enumerate(neighbors, n + k):
        rows[row, a * k:(a + 1) * k] = grades
        rows[row, b * k:(b + 1) * k] = -grades
    lower = np.r_[np.ones(n), counts, np.full(len(neighbors), -max_acoustic_step)]
    upper = np.r_[np.ones(n), counts, np.full(len(neighbors), max_acoustic_step)]
    weights = np.array([(daylight_weights or {}).get(name, 0.0) for name in names])
    objective = (-light[valid][:, None] * weights).ravel()
    result = optimize.milp(objective, integrality=np.ones(n * k),
                           bounds=optimize.Bounds(0, placement.ravel().astype(float)),
                           constraints=optimize.LinearConstraint(rows.tocsc(), lower, upper))
    assignment = np.full(light.shape, None, dtype=object)
    if not result.success:
        return {"success": False, "assignment": assignment, "message": result.message}
    assigned = np.argmax(result.x.reshape(n, k), axis=1)
    assignment[valid] = np.asarray(names, dtype=object)[assigned]
    measured_counts = np.bincount(assigned, minlength=k)
    return {"success": True, "assignment": assignment,
            "counts": dict(zip(names, map(int, measured_counts))), "score": float(-result.fun)}


def _mesh_indices(values, arity, vertex_count):
    indices = np.asarray(values)
    if not indices.size:
        return np.empty((0, arity), dtype=int)
    if (indices.ndim != 2 or indices.shape[1] != arity or not np.issubdtype(indices.dtype, np.integer)
            or indices.min() < 0 or indices.max() >= vertex_count):
        raise ValueError(f"Provide rows of {arity} valid integer vertex indices")
    if np.any(np.diff(np.sort(indices, axis=1), axis=1) == 0):
        raise ValueError("A constraint cannot repeat a vertex")
    return indices


def quad_planarity_warp_mm(vertices, quads):
    """Maximum absolute distance from each quad's vertices to its best-fit plane."""
    vertices = np.asarray(vertices, dtype=float)
    quads = _mesh_indices(quads, 4, len(vertices))
    centered = vertices[quads] - vertices[quads].mean(axis=1, keepdims=True)
    normals = np.linalg.svd(centered, full_matrices=False)[2][:, -1]
    return np.max(np.abs(np.einsum("fvc,fc->fv", centered, normals)), axis=1) * 1000


def planarize_pq_shapeop(V_target, quads, fair_triples=(), fixed_set=(), *,
                         planar_weight=1.0, fair_weight=0.05, target_weight=0.001,
                         max_iterations=100, tolerance_m=1e-6):
    """Locally project quads to planes, then solve the coupled mesh with fixed nodes."""
    sparse = _scipy().sparse
    target = np.asarray(V_target, dtype=float)
    if target.ndim != 2 or target.shape[1] != 3 or not np.isfinite(target).all():
        raise ValueError("Provide finite Nx3 target vertices")
    n = len(target)
    quads = _mesh_indices(quads, 4, n)
    triples = _mesh_indices(fair_triples, 3, n)
    fixed = np.array(list(map(index, fixed_set)), dtype=int)
    if not len(quads) or np.any((fixed < 0) | (fixed >= n)):
        raise ValueError("Provide quads and valid fixed vertex indices")
    if (index(max_iterations) <= 0 or not all(
            math.isfinite(w) and w > 0 for w in (planar_weight, target_weight, tolerance_m))
            or not math.isfinite(fair_weight) or fair_weight < 0):
        raise ValueError("Require positive plane/target weights and iteration limits, and nonnegative fairness")

    center = np.eye(4) - 0.25
    plane_scale, fair_scale, target_scale = np.sqrt([planar_weight, fair_weight, target_weight])
    plane = sparse.csr_matrix(
        (np.tile(center.ravel() * plane_scale, len(quads)),
         (np.repeat(np.arange(4 * len(quads)), 4), np.repeat(quads, 4, axis=0).ravel())),
        shape=(4 * len(quads), n))
    fair = sparse.csr_matrix(
        (np.tile(np.array([1, -2, 1]) * fair_scale, len(triples)),
         (np.repeat(np.arange(len(triples)), 3), triples.ravel())),
        shape=(len(triples), n))
    system = sparse.vstack([plane, fair, target_scale * sparse.eye(n)], format="csr")
    free = np.ones(n, dtype=bool)
    free[fixed] = False
    vertices = target.copy()
    iterations = 0
    converged = not free.any()
    if free.any():
        reduced = system[:, free]
        transpose = reduced.T
        solve = sparse.linalg.splu((transpose @ reduced).tocsc()).solve
        rhs_constant = np.vstack([np.zeros((4 * len(quads) + len(triples), 3)), target_scale * target])
        rhs_constant -= system[:, ~free] @ target[~free]
        for iterations in range(1, max_iterations + 1):
            local = center @ vertices[quads]
            u, singular, vectors = np.linalg.svd(local, full_matrices=False)
            projected = (u[:, :, :2] * singular[:, None, :2]) @ vectors[:, :2, :]
            rhs = rhs_constant.copy()
            rhs[:4 * len(quads)] += plane_scale * projected.reshape(-1, 3)
            updated = solve(transpose @ rhs)
            movement = np.linalg.norm(updated - vertices[free], axis=1).max()
            vertices[free] = updated
            if movement <= tolerance_m:
                converged = True
                break
    warp = quad_planarity_warp_mm(vertices, quads)
    deviation = np.linalg.norm(vertices - target, axis=1) * 1000
    return {"vertices": vertices, "quads": quads, "converged": converged, "iterations": iterations,
            "quad_planarity_warp_mm": warp, "max_warp_mm": float(warp.max()),
            "max_deviation_mm": float(deviation.max()), "rms_deviation_mm": float(np.sqrt(np.mean(deviation ** 2)))}
