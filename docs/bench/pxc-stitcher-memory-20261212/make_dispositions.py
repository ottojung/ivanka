#!/usr/bin/env python3
"""Apply the predeclared CHECK_REGISTRY.md waivers to the regenerated records.

Every check in the two acceptance records gets exactly one disposition:
PASS when it holds, WAIVED when its exact check name is in WAIVER_MAP.
Anything else is UNEXPLAINED and makes this script exit non-zero.

The waiver map is exact and must be fully used: a waiver whose check is not
present, or a failing check with no waiver, is an error. No check is ever
turned into a pass.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "evidence"
DESIGN = EVIDENCE / "design-checks.json"
EXACT = EVIDENCE / "exact-input-checks.json"
OUT = EVIDENCE / "check-dispositions.json"
OUT_DISPOSED = EVIDENCE / "design-checks-disposed.json"

# Exact check name -> waiver category.  Categories and their owners are
# defined in CHECK_REGISTRY.md; this table must match it.
WAIVER_MAP = {
    # Consolidated corrected-rule record.
    "exact_input.T_realizable_under_watchdog": "OWNER_DECISION_WATCHDOG",
    "exact_input.watchdog_covers_stitcher": "OWNER_DECISION_WATCHDOG",
    "exact_input.design_16GiB_AS_bound_would_censor": "HISTORICAL_SUPERSEDED",
    "exact_input.H_covers_container_projection": "OWNER_DECISION_PROFILE",
    "exact_input.W_covers_container_projection": "OWNER_DECISION_PROFILE",
    "exact_input.peak_monotone_in_contigs": "DATA_PROPERTY",
    "exact_input.exact_input_retained": "BLOCKED_INPUT",
    # Exact-input record.
    "design_stage0_as_bound_would_censor": "HISTORICAL_SUPERSEDED",
    "watchdog_clamp_covers_stitcher": "OWNER_DECISION_WATCHDOG",
    "watchdog_clamp_covers_stitcher_plus_reserve": "OWNER_DECISION_WATCHDOG",
    "corrected_T_realizable_under_watchdog": "OWNER_DECISION_WATCHDOG",
    "container_inflation_projection_exceeds_H": "OWNER_DECISION_PROFILE",
    "container_inflation_projection_exceeds_W_at_10GB": "OWNER_DECISION_PROFILE",
    "peak_monotone_in_contigs": "DATA_PROPERTY",
    "exact_input_retained": "BLOCKED_INPUT",
}

CATEGORY_OWNER = {
    "OWNER_DECISION_WATCHDOG": "founder / parent grant (watchdog wall ceiling)",
    "OWNER_DECISION_PROFILE": "founder / parent grant (pilot memory profile)",
    "HISTORICAL_SUPERSEDED": "none - historical finding",
    "DATA_PROPERTY": "none - data property",
    "INTRINSIC_LOWER_BOUND": "none - host measurement limit",
    "BLOCKED_INPUT": "parent PX-ADMIT grant (regenerate exact input)",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dispose(entries, waiver_map):
    """Dispose (source, entry) pairs as PASS or WAIVED; reject the rest.

    Returns (rows, used_waivers).  Raises ValueError for an unexplained
    failure or an unused waiver, so the registry cannot silently rot.
    """
    rows = []
    used = set()
    for source, entry in entries:
        name = entry["check"]
        holds = bool(entry["holds"])
        if holds:
            disposition, category = "PASS", None
        elif name in waiver_map:
            disposition, category = "WAIVED", waiver_map[name]
            used.add(name)
        else:
            disposition, category = "UNEXPLAINED", None
        rows.append({
            "source": source,
            "check": name,
            "holds": holds,
            "disposition": disposition,
            "category": category,
            "owner": CATEGORY_OWNER.get(category) if category else None,
        })
    unused = sorted(set(waiver_map) - used)
    if unused:
        raise ValueError(f"unused waiver(s): {unused}")
    unexplained = [r["check"] for r in rows if r["disposition"] == "UNEXPLAINED"]
    if unexplained:
        raise ValueError(f"unexplained failing check(s): {unexplained}")
    return rows, used


def main() -> int:
    design = json.loads(DESIGN.read_text())
    exact = json.loads(EXACT.read_text())
    sources = {
        "design_checks": {
            "path": str(DESIGN.relative_to(HERE)),
            "sha256": sha256(DESIGN),
            "checks": (design["curve"]["corrected_rule_rows"]
                       + design["exact_input"]["corrected_rule_rows"]),
        },
        "exact_input_checks": {
            "path": str(EXACT.relative_to(HERE)),
            "sha256": sha256(EXACT),
            "checks": exact["checks"],
        },
    }

    rows = []
    entries = []
    for source, payload in sources.items():
        entries.extend((source, entry) for entry in payload["checks"])
    rows, _ = dispose(entries, WAIVER_MAP)
    unexplained = [r["check"] for r in rows if r["disposition"] == "UNEXPLAINED"]

    by_category: dict[str, int] = {}
    for row in rows:
        if row["category"]:
            by_category[row["category"]] = by_category.get(row["category"], 0) + 1
    canonical = design["curve"]["canonical_checks"]
    result = {
        "generated_by": "make_dispositions.py",
        "registry": "CHECK_REGISTRY.md",
        "registry_sha256": sha256(HERE / "CHECK_REGISTRY.md"),
        "rule": design["rule"],
        "sources": {k: {"path": v["path"], "sha256": v["sha256"]}
                    for k, v in sources.items()},
        "summary": {
            "total": len(rows),
            "pass": sum(r["disposition"] == "PASS" for r in rows),
            "waived": sum(r["disposition"] == "WAIVED" for r in rows),
            "unexplained": len(unexplained),
            "by_category": dict(sorted(by_category.items())),
        },
        "canonical_as_written": {
            "hold": sum(bool(c["holds"]) for c in canonical),
            "fail": sum(not c["holds"] for c in canonical),
            "note": "original design checks; see CHECK_REGISTRY.md supersession table",
        },
        "dispositions": rows,
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    OUT_DISPOSED.write_text(json.dumps({
        "generated_by": "make_dispositions.py",
        "registry": result["registry"],
        "registry_sha256": result["registry_sha256"],
        "rule": result["rule"],
        "sources": result["sources"],
        "summary": result["summary"],
        "checks": result["dispositions"],
    }, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
