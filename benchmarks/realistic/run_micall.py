"""Run the realistic cohort through frozen MiCall with IVA and with Ivanka.

Uses the blind benchmark image (benchmarks/blind) in its open-cohort mode,
which also keeps each arm's final consensus table. Cases are split into
shards run as parallel containers with no network.

    python -m benchmarks.realistic.run_micall COHORT_DIR WORK_DIR --image IMAGE \
        [--shards 8] [--read-length 251] [--min-depth 1000]

--read-length and --min-depth pick the cases to run; frozen MiCall's
merge-mates step panics on 301-cycle reads.

WORK_DIR/metrics.jsonl gets one line per case, with its case id;
WORK_DIR/consensus/<case>/<arm>.conseq.csv holds the consensus tables.
"""
import argparse
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECTS = {"hiv_nfl": "NFLHIVDNA", "hiv_v3": "V3LOOP", "hla_b": "HLA-B"}


def project(design):
    return "MidHCV" if design.startswith("hcv_") else PROJECTS[design]


def chosen(cases, read_length=None, min_depth=None):
    """The cases with that read length and at least that depth."""
    return [c for c in cases
            if (read_length is None or c["spec"]["read_length"] == read_length)
            and (min_depth is None or c["spec"]["depth"] >= min_depth)]


def stage(cohort, work, shards, read_length=None, min_depth=None):
    """Hard-link each case's reads into WORK/stage/<shard>/<case>/; return shard case lists."""
    cases = json.loads((Path(cohort) / "cohort.json").read_text())["cases"]
    cases = chosen(cases, read_length, min_depth)
    plan = [[] for _ in range(shards)]
    for i, case in enumerate(cases):
        shard = i % shards
        target = Path(work) / "stage" / str(shard) / case["id"]
        target.mkdir(parents=True)
        for mate in ("R1", "R2"):
            os.link(Path(cohort) / case["id"] / "reads" / f"{mate}.fastq.gz",
                    target / f"{mate}.fastq.gz")
        (target / "project_code.txt").write_text(project(case["spec"]["design"]) + "\n")
        plan[shard].append(case["id"])
    return [sorted(p) for p in plan]


def run_shard(image, work, shard, podman=("podman",)):
    out = Path(work) / "out" / str(shard)
    out.mkdir(parents=True)
    command = [*podman, "run", "--rm", "--network=none", "--read-only",
               "--tmpfs", "/tmp:rw,size=8g",
               "-v", f"{Path(work).resolve() / 'stage' / str(shard)}:/input:ro",
               "-v", f"{out.resolve()}:/output:rw", image, "/input", "/output",
               "--keep-consensus"]
    with (Path(work) / f"shard-{shard}.log").open("w") as log:
        return subprocess.run(command, stdout=log, stderr=subprocess.STDOUT).returncode


def collate(work, plan):
    """Name each metrics line by its case and gather the consensus tables."""
    lines = []
    for shard, cases in enumerate(plan):
        out = Path(work) / "out" / str(shard)
        metrics = out / "metrics.jsonl"
        for line in (metrics.read_text().splitlines() if metrics.is_file() else []):
            record = json.loads(line)
            case = cases[record["sample"]]
            lines.append(json.dumps({"case": case, **record}, sort_keys=True))
            for arm in ("iva", "ivanka"):
                table = out / "consensus" / f"{record['sample']}-{arm}.conseq.csv"
                if table.is_file():
                    target = Path(work) / "consensus" / case / f"{arm}.conseq.csv"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(table, target)
    (Path(work) / "metrics.jsonl").write_text("".join(line + "\n" for line in sorted(lines)))
    return len(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("cohort")
    parser.add_argument("work")
    parser.add_argument("--image", required=True)
    parser.add_argument("--shards", type=int, default=8)
    parser.add_argument("--read-length", type=int)
    parser.add_argument("--min-depth", type=float)
    args = parser.parse_args()
    plan = stage(args.cohort, args.work, args.shards, args.read_length, args.min_depth)
    (Path(args.work) / "plan.json").write_text(json.dumps(plan, indent=1) + "\n")
    with ThreadPoolExecutor(args.shards) as pool:
        codes = list(pool.map(lambda s: run_shard(args.image, args.work, s), range(args.shards)))
    print(json.dumps({"shard_exit_codes": codes, "cases": collate(args.work, plan)}))


if __name__ == "__main__":
    main()
