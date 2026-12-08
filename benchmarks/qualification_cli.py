"""Execute the fixed catalogue on an explicitly supplied prevalidated panel."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from benchmarks.qualification_dsl import Panel, REVISION
from benchmarks.qualifications import CATALOGUE
from benchmarks.performance_tag import TaggedVersion
from benchmarks.workplan import Context, FACTS, GRAPH


def evaluate(data, names):
    panel = Panel.parse(data)
    return {name: CATALOGUE[name].evaluate(panel) for name in names}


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
    parser.add_argument("--qualification", action="append", choices=CATALOGUE)
    args = parser.parse_args(argv)
    if args.list:
        print("\n".join(CATALOGUE))
        return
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
