"""Fit a metre-scale roof OBJ to a SurfaceCraft STEP solid.

Adapted from the supplied ArchDesign SurfaceCraft adapter (MIT).
The optional SurfaceCraft CLI is a separate MIT/Apache-2.0 tool.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import time


TOLERANCE_MM = 5.0


def readback_metrics(stats: dict) -> dict:
    return {
        "measured_vertices": stats["count"],
        "unmeasured_vertices": stats["unmeasured"],
        "not_facing_vertices": stats["not_facing"],
        "step_sheet_rms_mm": stats["rms"],
        "step_sheet_max_abs_mm": max(abs(stats["min"]), abs(stats["max"])),
    }


def scale_obj_to_mm(source: Path, destination: Path) -> int:
    """Write positions and faces only, preserving axis, origin and vertex order."""
    vertices = faces = 0
    with source.open(encoding="utf-8-sig") as original, destination.open("x", encoding="ascii") as scaled:
        scaled.write("# Coordinates in millimetres (metre OBJ x1000)\n")
        for lineno, line in enumerate(original, 1):
            fields = line.split("#", 1)[0].split()
            if not fields:
                continue
            if fields[0] == "v":
                xyz = [float(value) * 1000 for value in fields[1:4]]
                if len(xyz) != 3 or not all(map(math.isfinite, xyz)):
                    raise ValueError(f"Invalid OBJ vertex at line {lineno}")
                scaled.write("v " + " ".join(format(value, ".17g") for value in xyz) + "\n")
                vertices += 1
            elif fields[0] == "f":
                indices = [int(value.split("/", 1)[0]) for value in fields[1:]]
                if len(indices) < 3 or 0 in indices:
                    raise ValueError(f"Invalid OBJ face at line {lineno}")
                scaled.write("f " + " ".join(map(str, indices)) + "\n")
                faces += 1
    if vertices < 3 or not faces:
        raise ValueError("The metre OBJ must contain a roof surface with vertices and faces")
    return vertices


def build_autosurface_batch(target_quads: int, thickness_mm: float) -> dict:
    # A fresh batch assigns IDs 1–4 to the source mesh, layout, fit, and reimported sheet.
    commands = [
        ("mesh.import", {"path": "roof_mm.obj", "name": "roof_input", "units": "mm"}),
        ("quad.create", {"mesh": "roof_input", "name": "roof_layout", "target_quads": target_quads}),
        ("surface.auto", {"object": "roof_layout", "name": "roof_surface", "tolerance": TOLERANCE_MM}),
        ("export.step", {"objects": [3], "path": "roof_sheet.step", "name": "Fitted roof sheet"}),
        ("import.step", {"path": "roof_sheet.step", "name": "fit_readback"}),
        ("deviation.stats", {
            "object": "roof_input", "against": 4, "bands": [TOLERANCE_MM],
            "facing": False, "max_distance": 40000,
        }),
        ("surface.thicken", {"object": 3, "name": "roof_solid", "thickness": thickness_mm}),
        ("export.step", {"objects": ["roof_solid"], "path": "roof_candidate.step", "name": "Roof solid"}),
        ("import.step", {"path": "roof_candidate.step", "name": "solid_readback"}),
    ]
    return {"commands": [{"command": command, "params": params} for command, params in commands]}


def evaluate_autosurface_report(report: dict, vertex_count: int, *, include_diagnostics: bool = False) -> dict:
    steps = report.get("steps", [])
    for step in steps:
        if step.get("ok") is not True:
            raise RuntimeError(f"{step.get('command')}: {step.get('error', 'SurfaceCraft step failed')}")
    if report.get("ok") is not True or len(steps) != 9:
        raise RuntimeError("SurfaceCraft did not complete the AutoSurface batch")

    source, _, fit, _, sheet, deviation, thickened, export, solid = (step["result"] for step in steps)
    stats = deviation["stats"]
    metrics = readback_metrics(stats)
    max_mm = metrics["step_sheet_max_abs_mm"]
    rms_mm = metrics["step_sheet_rms_mm"]
    solid_faces = solid["faces"]
    single_solid = (
        export["content"] == "solids" and export["bodies"] == 1
        and len(solid["bodies"]) == len(solid_faces) == 1
        and solid_faces[0] == thickened["faces"] > 0
        and not solid["refused"]
    )
    passed = (
        source["vertices"] == vertex_count
        and source["source_units"] == "mm" and source["scale_factor"] == 1
        and len(fit["blocks"]) == 1
        and fit["within_tolerance"] is True
        and sheet["bodies"] == [4]
        and not sheet["refused"]
        and stats["count"] == vertex_count
        and stats["unmeasured"] == stats["not_facing"] == 0
        and math.isfinite(max_mm) and max_mm <= TOLERANCE_MM
        and math.isfinite(rms_mm) and rms_mm >= 0
        and single_solid
    )
    summary = {
        "passed": passed,
        "surfacecraft_input_units": source["source_units"],
        "bbox_min_mm": source["bbox_min"],
        "bbox_max_mm": source["bbox_max"],
        "vertices": vertex_count,
        "measured_vertices": stats["count"],
        "unmeasured_vertices": stats["unmeasured"],
        "fit_patches": sum(block["patches"] for block in fit["blocks"]),
        "fit_within_tolerance": fit["within_tolerance"],
        "fit_max_mm": fit["max"],
        "step_sheet_rms_mm": rms_mm,
        "step_sheet_max_abs_mm": max_mm,
        "tolerance_mm": TOLERANCE_MM,
        "solid_faces": solid_faces,
    }
    if include_diagnostics:
        summary.update(not_facing_vertices=stats["not_facing"], single_solid_readback=single_solid)
    return summary


def evaluate_patch_report(patch_out: dict) -> dict:
    """Summarize an existing `surface.patch` result for manual investigation."""
    sides = patch_out.get("sides", [])
    folded = any(side.get("folded", False) for side in [patch_out, *sides])
    return {
        "passed": bool(patch_out.get("within_tolerance") and patch_out.get("within_targets") and not folded),
        "folded": folded,
        "within_tolerance": bool(patch_out.get("within_tolerance")),
        "within_targets": bool(patch_out.get("within_targets")),
        "rms_mm": patch_out.get("rms"),
        "max_mm": patch_out.get("max"),
        "max_side_gap_mm": max((side.get("gap_max_mm", 0) or 0 for side in sides), default=0),
        "max_side_angle_deg": max((side.get("angle_max_deg", 0) or 0 for side in sides), default=0),
        "max_side_curvature_error": max(
            (side["curvature_error_max"] for side in sides if side.get("curvature_error_max") is not None),
            default=None,
        ),
    }


def run_autosurface(source: Path, output: Path, cli: Path, target_quads: int, thickness_mm: float,
                    timeout: float, *, keep_unqualified: bool = False) -> dict:
    started = time.perf_counter()
    output.mkdir()
    vertex_count = scale_obj_to_mm(source, output / "roof_mm.obj")
    batch = build_autosurface_batch(target_quads, thickness_mm)
    batch_path = output / "batch.json"
    batch_path.write_text(json.dumps(batch, indent=2) + "\n", encoding="utf-8")
    candidate = output / "roof_candidate.step"
    try:
        result = subprocess.run(
            [str(cli), "run", batch_path.name], cwd=output, capture_output=True, timeout=timeout, check=False,
        )
        (output / "surfacecraft.json").write_bytes(result.stdout)
        if result.stderr:
            (output / "surfacecraft.stderr.log").write_bytes(result.stderr)
        if result.returncode:
            raise RuntimeError(f"SurfaceCraft exited {result.returncode}; see {output}")
        summary = evaluate_autosurface_report(
            json.loads(result.stdout), vertex_count, include_diagnostics=keep_unqualified,
        )
        summary.update(input_obj=str(source), target_quads=target_quads, thickness_mm=thickness_mm,
                       scale_factor=1000, elapsed_s=round(time.perf_counter() - started, 3))
        if summary["passed"]:
            delivery = output / "roof.step"
            candidate.rename(delivery)
            summary["step"] = str(delivery)
        elif keep_unqualified and summary["single_solid_readback"]:
            diagnostic = output / "unqualified_roof.step"
            candidate.rename(diagnostic)
            summary["unqualified_step"] = str(diagnostic)
        (output / "report.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        return summary
    finally:
        candidate.unlink(missing_ok=True)


def run_autosurface_ladder(source: Path, output: Path, cli: Path, target_quads: list[int],
                           thickness_mm: float, timeout: float) -> dict:
    started = time.perf_counter()
    output.mkdir()
    attempts = []
    best = best_rank = None
    for index, quads in enumerate(target_quads, 1):
        attempt_dir = output / f"attempt-{index:02d}-quads-{quads}"
        attempt_started = time.perf_counter()
        try:
            attempt = run_autosurface(source, attempt_dir, cli, quads, thickness_mm, timeout,
                                      keep_unqualified=True)
        except (RuntimeError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
            attempt = {"passed": False, "error": str(exc)}
            raw = attempt_dir / "surfacecraft.json"
            if raw.is_file():
                try:
                    raw_report = json.loads(raw.read_bytes())
                except (json.JSONDecodeError, UnicodeDecodeError):
                    raw_report = {}
                steps = {s["command"]: s["result"] for s in raw_report.get("steps", []) if s.get("ok") is True}
                if "deviation.stats" in steps:
                    attempt.update(readback_metrics(steps["deviation.stats"]["stats"]))
                if "surface.auto" in steps:
                    attempt["fit_max_mm"] = steps["surface.auto"].get("max")
        attempt["target_quads"] = quads
        attempt["directory"] = attempt_dir.name
        attempt.setdefault("elapsed_s", round(time.perf_counter() - attempt_started, 3))
        attempts.append(attempt)
        if attempt["passed"]:
            best = attempt
            break
        if (attempt_dir / "roof_sheet.step").is_file() or (attempt_dir / "unqualified_roof.step").is_file():
            # Prefer more complete coverage before comparing the measured error.
            error_mm = attempt.get("step_sheet_max_abs_mm")
            fit_mm = attempt.get("fit_max_mm")
            rank = (-attempt.get("measured_vertices", 0), error_mm if error_mm is not None else math.inf,
                    fit_mm if fit_mm is not None else math.inf)
            if best_rank is None or rank < best_rank:
                best = attempt
                best_rank = rank

    summary = {
        "passed": bool(best and best["passed"]),
        "tolerance_mm": TOLERANCE_MM,
        "elapsed_s": round(time.perf_counter() - started, 3),
        "attempts": attempts,
    }
    if best:
        summary["selected_target_quads"] = best["target_quads"]
        summary["selected_attempt"] = best["directory"]
        summary["step_sheet_max_abs_mm"] = best.get("step_sheet_max_abs_mm")
        directory = output / best["directory"]
        if best["passed"]:
            summary["step"] = str(shutil.copy2(directory / "roof.step", output / "roof.step"))
        else:
            solid = directory / "unqualified_roof.step"
            segment = solid if solid.is_file() else directory / "roof_sheet.step"
            if segment.is_file():
                summary["unqualified_step"] = str(shutil.copy2(segment, output / "best_unqualified.step"))
    (output / "report.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return summary


def parse_quads_ladder(value: str) -> list[int]:
    try:
        quads = [int(item) for item in value.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("use comma-separated positive integers for --auto-quads") from None
    if not all(q > 0 for q in quads):
        raise argparse.ArgumentTypeError("use comma-separated positive integers for --auto-quads")
    return quads


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_obj", type=Path, help="roof surface OBJ in metres, before thickness")
    parser.add_argument("output_dir", type=Path, help="new directory for the result and evidence")
    parser.add_argument("--cli", type=Path, help="surfacecraft-cli executable, otherwise use PATH")
    parser.add_argument("--target-quads", type=int, default=36)
    parser.add_argument("--auto-quads", type=parse_quads_ladder, help="try comma-separated quad targets in order")
    parser.add_argument("--thickness-mm", type=float, default=350.0)
    parser.add_argument("--timeout", type=float, default=300.0, help="native CLI timeout in seconds")
    args = parser.parse_args(argv)
    if args.input_obj.suffix.lower() != ".obj" or not args.input_obj.is_file():
        parser.error("provide an existing metre-scale OBJ")
    cli = args.cli or shutil.which("surfacecraft-cli")
    if not cli or not Path(cli).is_file():
        parser.error("surfacecraft-cli was not found; use --cli or add it to PATH")
    if args.target_quads <= 0 or not all(
        math.isfinite(value) and value > 0 for value in (args.thickness_mm, args.timeout)
    ):
        parser.error("target quads, thickness and timeout must be positive")
    try:
        run = run_autosurface_ladder if args.auto_quads else run_autosurface
        summary = run(args.input_obj.resolve(), args.output_dir.resolve(), Path(cli).resolve(),
                      args.auto_quads or args.target_quads, args.thickness_mm, args.timeout)
        print(json.dumps(summary, allow_nan=False))
        return 0 if summary["passed"] else 2
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"AutoSurface failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
