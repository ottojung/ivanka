"""Read likelihood and support coverage from one authenticated snapshot."""
import argparse
import json
from pathlib import Path
import tempfile

from . import branch_data
from . import exact_likelihood as exact
from . import likelihood_coverage as likelihood
from . import read_support_coverage as support

SCHEMA = "ivanka.joint-diagnostic-coverage.v1"


def summarize(report):
    left = likelihood.summarize(report)
    right = support.summarize(report)
    exact.require(left["denominator"] == right["denominator"],
                  "diagnostic coverage denominator differs")
    for cohort, stages in left["signed"].items():
        for stage, bucket in stages.items():
            exact.require(bucket["eligible"] == right["signed"][cohort][stage]["eligible"],
                          "diagnostic eligible stage count differs")
    return {"schema": SCHEMA, "qualification_claim": False,
            "denominator": left["denominator"], "likelihood": left["signed"],
            "support": right["signed"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-repository", type=Path)
    parser.add_argument("--snapshot")
    args = parser.parse_args()
    exact.require((args.snapshot_repository is None) == (args.snapshot is None),
                  "both local signed repository and exact snapshot required")
    if args.snapshot_repository is None:
        with tempfile.TemporaryDirectory(prefix="joint-diagnostic-coverage-") as directory:
            branch = branch_data.Branch(directory)
            tip = branch.tip()
            exact.require(tip is not None, "signed benchmark-data unavailable")
            frame = branch.read(tip)
    else:
        tip = args.snapshot
        frame = branch_data.read_local_commit(args.snapshot_repository, tip)
    report = json.loads(branch_data.unpack(frame)["runs.json"])
    print(json.dumps({"snapshot_commit": tip, **summarize(report)},
                     sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
