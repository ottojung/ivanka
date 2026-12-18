"""Report maybe_normalized_alignment_score for every row and arm.

0..1 known-truth alignment on synthetic rows (hybrid alignment / 10000);
exactly 0 on physical rows, which have no known truth. It is the sixth scored
QMET advantage (a tie on every physical row). Read-only: writes no evidence.
"""
import argparse
from decimal import Decimal
import json
import subprocess
import sys
from pathlib import Path

from benchmarks.qualification_dsl import (
    ROSTER, Panel, Physical, Synthetic, exact_fraction_text,
)
from benchmarks.qualifications import MaybeNormalizedAlignment

SCHEMA = "ivanka.maybe-normalized-alignment-score.v1"


def report(panel):
    rows = []
    for row in panel.rows:
        values = {}
        for tool in ROSTER:
            v = MaybeNormalizedAlignment.get(row, tool)
            values[tool] = None if v is None else {
                "exact": exact_fraction_text(v), "approx": float(v)}
        rows.append({"id": row.id, "scope": row.scope.value,
                     "known_truth": row.scope is Synthetic, "values": values})
    counts = {scope.value: sum(1 for r in panel.rows if r.scope is scope)
              for scope in (Physical, Synthetic)}
    return {"schema": SCHEMA, "metric": MaybeNormalizedAlignment.name,
            "qualification_claim": False, "scored": True,
            "definition": ("synthetic: hybrid_alignment / 10000 (known truth); "
                           "physical: 0 for every successful arm (no known truth, "
                           "declared constant, not a measurement); failed, missing or "
                           "unmeasured arms: null"),
            "rows_by_scope": counts, "rows": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", nargs="?", type=Path,
                        help="prevalidated panel JSON; omit to read live evidence")
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--candidate-identity")
    parser.add_argument("--snapshot-repository", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.panel is not None:
        if args.evidence_root or args.candidate_identity or args.snapshot_repository:
            parser.error("a panel file excludes live evidence options")
        panel = Panel.parse(json.loads(args.panel.read_bytes(), parse_float=Decimal))
        provenance = {"panel": str(args.panel)}
    else:
        from benchmarks.work_evidence import live_context
        try:
            context, provenance = live_context(root=args.evidence_root,
                                               identity=args.candidate_identity,
                                               repository=args.snapshot_repository)
        except (OSError, ValueError, KeyError, ArithmeticError, subprocess.SubprocessError) as exc:
            parser.error("live evidence unavailable: " + str(exc))
        panel = context.panel
        provenance = {k: provenance.get(k) for k in ("snapshot", "source", "identity")}
    doc = {**report(panel), "provenance": provenance}
    text = json.dumps(doc, indent=2, allow_nan=False) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        with open(args.out, "x") as f:
            f.write(text)


if __name__ == "__main__":
    main()
