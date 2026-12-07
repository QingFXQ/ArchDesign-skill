"""Offline dual-baseline visual check for fixed-camera renders.

MIT License (clean-room implementation for ArchDesign-skill).
Adapted from the research pack's arch_visual_edit_core.py. Algorithmic
inspiration: ViSculpt (arXiv:2608.24169), dual-baseline effect verification.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np


EFFECT_THRESHOLDS = {"subtle": (1.0, 0.05), "medium": (2.0, 0.15), "strong": (3.0, 0.25)}


def blur_rgb(image):
    """Separable 3x3 Gaussian with a reflected boundary and no OpenCV dependency."""
    padded = np.pad(image.astype(np.float32), ((0, 0), (1, 1), (0, 0)), mode="reflect")
    horizontal = (padded[:, :-2] + 2 * padded[:, 1:-1] + padded[:, 2:]) * 0.25
    padded = np.pad(horizontal, ((1, 1), (0, 0), (0, 0)), mode="reflect")
    return (padded[:-2] + 2 * padded[1:-1] + padded[2:]) * 0.25


def evaluate_visual_effect(baseline_a, baseline_b, after_img, roi_mask,
                           expected_level="medium", pixel_delta_floor=3.0,
                           max_baseline_noise=5.0, no_effect_fraction=0.01, min_eval_pixels=256):
    """Compare aligned RGB arrays in [0, 255] inside a same-size 2D ROI mask."""
    images = tuple(np.asarray(image) for image in (baseline_a, baseline_b, after_img))
    mask = np.asarray(roi_mask) > 0
    if (mask.ndim != 2 or any(image.shape != (*mask.shape, 3) for image in images)
        or any(not np.isfinite(image).all() or np.any(image < 0) or np.any(image > 255) for image in images)):
        raise ValueError("Expected aligned RGB images in [0, 255] and a matching 2D ROI mask")
    if expected_level not in EFFECT_THRESHOLDS:
        raise ValueError("Expected level must be subtle, medium or strong")
    if (not all(math.isfinite(x) and x >= 0 for x in (pixel_delta_floor, max_baseline_noise))
        or not 0 <= no_effect_fraction <= 1 or type(min_eval_pixels) is not int or min_eval_pixels < 1):
        raise ValueError("Invalid visual effect thresholds")
    eval_pixels = int(np.count_nonzero(mask))
    if eval_pixels < min_eval_pixels:
        return {"verdict": "INCONCLUSIVE", "reason": "too_few_pixels", "eval_pixels": eval_pixels}

    a, b, after = map(blur_rgb, images)
    baseline_p95 = float(np.percentile(np.abs(a - b).mean(axis=2)[mask], 95))
    if baseline_p95 > max_baseline_noise:
        return {"verdict": "INCONCLUSIVE", "reason": "baseline_noise_too_high",
                "eval_pixels": eval_pixels, "baseline_p95": round(baseline_p95, 3)}

    noise_threshold = max(pixel_delta_floor, baseline_p95)
    delta_map = np.abs(after - (a + b) * 0.5).mean(axis=2)
    delta = delta_map[mask]
    mean_diff = float(delta.mean())
    changed_fraction = float(np.count_nonzero(delta > noise_threshold) / eval_pixels)
    min_mean, min_fraction = EFFECT_THRESHOLDS[expected_level]
    if mean_diff <= noise_threshold and changed_fraction <= no_effect_fraction:
        verdict = "NO_EFFECT"
    elif mean_diff >= min_mean and changed_fraction >= min_fraction:
        verdict = "VISIBLE"
    else:
        verdict = "TOO_SUBTLE"
    return {"verdict": verdict, "eval_pixels": eval_pixels, "baseline_p95": round(baseline_p95, 3),
            "noise_threshold": round(noise_threshold, 3), "mean_abs_diff": round(mean_diff, 3),
            "changed_fraction": round(changed_fraction, 4), "delta_map": delta_map}


def main(argv=None):
    from PIL import Image

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline_a", "baseline_b", "after", "roi"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--level", choices=EFFECT_THRESHOLDS, default="medium")
    args = parser.parse_args(argv)
    arrays = []
    for path, mode in zip((args.baseline_a, args.baseline_b, args.after, args.roi), ("RGB", "RGB", "RGB", "L")):
        with Image.open(path) as image:
            arrays.append(np.array(image.convert(mode)))
    report = evaluate_visual_effect(*arrays, expected_level=args.level)
    report.pop("delta_map", None)
    print(json.dumps(report, allow_nan=False))
    return 0 if report["verdict"] == "VISIBLE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
