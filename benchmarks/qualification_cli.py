"""Execute the fixed catalogue on an explicitly supplied prevalidated panel."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from benchmarks.qualification_dsl import Panel, REVISION
from benchmarks.qualifications import CATALOGUE


def evaluate(data, names):
    panel = Panel.parse(data)
    return {name: CATALOGUE[name].evaluate(panel) for name in names}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", nargs="?", type=Path)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--qualification", action="append", choices=CATALOGUE)
    args = parser.parse_args(argv)
    if args.list:
        print("\n".join(CATALOGUE))
        return
    if args.panel is None:
        parser.error("a panel JSON file is required")
    raw = args.panel.read_bytes()
    data = json.loads(raw, parse_float=Decimal)
    report = {
        "specification": REVISION,
        "panel_sha256": hashlib.sha256(raw).hexdigest(),
        "qualification_claim": False,
        "evidence_authentication": "not_performed_by_this_evaluator",
        "results": evaluate(data, args.qualification or CATALOGUE),
    }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
