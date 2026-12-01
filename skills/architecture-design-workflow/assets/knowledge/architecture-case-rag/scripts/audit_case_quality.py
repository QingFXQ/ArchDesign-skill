#!/usr/bin/env python3
"""Report missing drawing kinds in the case image register."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from build_index import RAG_ROOT


DEFAULT_INDEX = RAG_ROOT / "index" / "cases.json"


def audit(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Check registered image kinds and links against the case rating guide."""
    issues = []
    for record in records:
        if str(record.get("quality", "")).count("★") < 4:
            continue
        kinds = {
            str(image.get("kind", ""))
            for image in record.get("images") or []
            if isinstance(image, dict) and isinstance(image.get("url"), str) and image["url"].strip()
        }
        normalized_kinds = {kind.strip().lower().replace("_", "-") for kind in kinds}
        site_plan = "site-plan" in normalized_kinds
        plan = any(
            kind == "plan"
            or kind == "floor-plan"
            or (kind.startswith("plan-") and not {"roof", "site", "location"}.intersection(kind.split("-")))
            for kind in normalized_kinds
        )
        section = any(
            (kind == "section" or kind.startswith("section-"))
            and not {"detail", "perspective", "sketch", "model"}.intersection(kind.split("-"))
            for kind in normalized_kinds
        )
        photo = any("photo" in kind for kind in normalized_kinds)
        stars = str(record.get("quality", "")).count("★")
        required = {"plan": plan, "section": section, "photo": photo}
        if stars >= 5:
            required = {"site-plan": site_plan, **required, "photo": photo}
        if not all(required.values()):
            issues.append({
                "id": record.get("id"), "quality": record.get("quality"), "path": record.get("path"),
                "missing": [name for name, present in required.items() if not present],
                "image_kinds": sorted(kinds),
            })
    return {
        "four_star_or_higher": sum(str(item.get("quality", "")).count("★") >= 4 for item in records),
        "issues": issues,
        "scope": "图类登记与非空链接。图面及分析内容需人工核查。",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="审计 Architecture Case 质量星级与图面 metadata")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    report = audit(json.loads(args.index.read_text(encoding="utf-8")))
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
