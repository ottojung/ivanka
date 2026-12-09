"""Execute the fixed catalogue on an explicitly supplied prevalidated panel."""
import argparse
from decimal import Decimal
import hashlib
import json
import subprocess
from pathlib import Path

from benchmarks.qualification_dsl import EvidenceSummary, Panel, REVISION
from benchmarks.qualifications import CATALOGUE
from benchmarks.performance_tag import TaggedVersion
from benchmarks.workplan import Context, FACTS, GRAPH


def evaluate(data, names):
    panel = Panel.parse(data)
    reports = {name: CATALOGUE[name].evaluate(panel) for name in names}
    return {name: {**report, "evidence_summary": EvidenceSummary(report)}
            for name, report in reports.items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", nargs="?", type=Path)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--work", action="store_true", help="query the stateless work graph")
    parser.add_argument("--fact", action="append", choices=FACTS, default=[],
                        help="externally verified current fact (not authenticated by CLI)")
    parser.add_argument("--source", help="exact current measured source identity")
    parser.add_argument("--tag-baseline", type=Path,
                        help="prevalidated JSON containing tag, source and panel")
    parser.add_argument("--live", action="store_true",
                        help="use current snapshot and shared private evidence")
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--candidate-identity", help="inspect an exact integrated image; does not select a campaign")
    parser.add_argument("--details", action="store_true",
                        help="include every pending/resolved evidence row in live output")
    parser.add_argument("--performance-tag")
    parser.add_argument("--snapshot-repository", type=Path)
    parser.add_argument("--qualification", action="append", choices=CATALOGUE)
    args = parser.parse_args(argv)
    if args.list:
        print("\n".join(CATALOGUE))
        return
    live = args.live or (args.work and args.panel is None)
    if live:
        if not args.work or args.panel or args.fact or args.source or args.tag_baseline or args.qualification:
            parser.error("live work mode cannot accept manual panels, facts, sources or baselines")
        from benchmarks.work_evidence import live_context
        try:
            context, provenance = live_context(root=args.evidence_root,
                                               identity=args.candidate_identity,
                                               tag=args.performance_tag,
                                               repository=args.snapshot_repository)
        except (OSError, ValueError, KeyError, ArithmeticError, subprocess.SubprocessError) as exc:
            parser.error("live evidence unavailable: " + str(exc))
        results = GRAPH.query(context)
        if not args.details:
            for node in ("EvidenceCollection", "P5"):
                check = results["nodes"][node]["check"]
                check["resolved_count"] = len(check.pop("resolved"))
                check.pop("pending")
        print(json.dumps({"specification": REVISION, "qualification_claim": False,
                          "evidence_authentication": "signed_public_snapshot_and_shared_private_records",
                          "provenance": provenance, "results": results},
                         indent=2, allow_nan=False))
        return
    if any((args.evidence_root, args.candidate_identity, args.performance_tag, args.snapshot_repository, args.details)):
        parser.error("live evidence options require live work mode")
    if args.panel is None:
        parser.error("a panel JSON file is required")
    if (args.fact or args.source or args.tag_baseline) and not args.work:
        parser.error("--fact, --source and --tag-baseline require --work")
    if args.work and args.qualification:
        parser.error("--work and --qualification are mutually exclusive")
    raw = args.panel.read_bytes()
    data = json.loads(raw, parse_float=Decimal)
    if args.work:
        # Only explicitly supplied facts, never flags hidden in the panel.
        baseline = None
        if args.tag_baseline is not None:
            b = json.loads(args.tag_baseline.read_bytes(), parse_float=Decimal)
            baseline = TaggedVersion(b["tag"], b["source"], Panel.parse(b["panel"]))
        results = GRAPH.query(Context(Panel.parse(data), frozenset(args.fact),
                                      args.source, baseline))
    else:
        results = evaluate(data, args.qualification or CATALOGUE)
    report = {
        "specification": REVISION,
        "panel_sha256": hashlib.sha256(raw).hexdigest(),
        "qualification_claim": False,
        "evidence_authentication": "not_performed_by_this_evaluator",
        "supplied_work_facts": args.fact,
        "results": results,
    }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
