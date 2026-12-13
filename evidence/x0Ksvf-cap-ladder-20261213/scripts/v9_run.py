"""Generate, run and seal the fixed v9 arms, then score post hoc.

Phases are strictly ordered: generate the declared cases, run every arm with
only read paths, seal all outputs by digest, and only then open hidden truth for
post hoc scoring. The assembler never receives truth, labels, a seed argument
or an environment. This is benchmark analysis, not an integrated MiCall panel.
"""
import argparse
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import v9_harness as h

BIN = {arm: h.EVIDENCE / "bin" / f"ivanka-{arm}"
       for arm in h.SEALED_BINARIES}

DENSE_SEEDS = tuple(range(12000, 12008))
WIDTH_SEEDS = tuple(range(12008, 12016))
DENSE_MOLECULES = 520
DENSE_PAIRS = 40000
ARMS = ("off", "on16", "on32", "on64", "on96", "on128")

# panel -> (case root, pool, molecules, pairs, seeds, arms)
PANELS = {
    "dense40000": ("dense40000", "jackpot", DENSE_MOLECULES, DENSE_PAIRS,
                   DENSE_SEEDS, ARMS),
    "width520": ("width520", "independent", 520, 520,
                 WIDTH_SEEDS, ARMS),
}

RUNS = h.OUT / "runs.jsonl"
SEAL = h.OUT / "SEAL.sha256"
SUMMARY = h.OUT / "summary.json"


def case_root(panel):
    return h.DATA / PANELS[panel][0]


def case_for(panel, seed):
    if panel == "noumi":
        return h.DATA / "noumi" / h.noumi_case_name(seed)
    _root, pool, molecules, _pairs, _seeds, _arms = PANELS[panel]
    return case_root(panel) / h.case_name(pool, molecules, seed)


def tasks():
    for panel, (_root, _pool, molecules, pairs, seeds, arms) in PANELS.items():
        for seed in seeds:
            for arm in arms:
                yield arm, panel, seed
    for seed in (WIDTH_SEEDS[0], WIDTH_SEEDS[1]):
        for arm in ("off", "on64"):
            yield arm, "noumi", seed


def phase_pins():
    checks = {}
    for label, digest in h.PINS.items():
        origin, relative = label.split(":", 1)
        root = (h.MAIN if origin == "main" else h.HARNESS)
        actual = h.sha256_file(root / relative)
        checks[label] = {"declared": digest, "actual": actual,
                         "ok": actual == digest}
    for arm, digest in h.SEALED_BINARIES.items():
        actual = h.sha256_file(BIN[arm])
        checks[f"binary:{arm}"] = {"declared": digest, "actual": actual,
                                   "ok": actual == digest}
    path = h.OUT / "pins.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(checks, indent=1, sort_keys=True) + "\n")
    failed = [name for name, check in checks.items() if not check["ok"]]
    print(f"pins: {len(checks) - len(failed)}/{len(checks)} ok"
          + (f"; FAILED {failed}" if failed else ""))
    return not failed


def phase_generate():
    manifests = {}
    for panel, (_root, pool, molecules, pairs, seeds, _arms) in PANELS.items():
        for seed in seeds:
            manifest = h.ensure_case(case_root(panel), molecules, seed, pairs,
                                     pool=pool)
            manifests[f"{panel}/{h.case_name(pool, molecules, seed)}"] = manifest
    for seed in (WIDTH_SEEDS[0], WIDTH_SEEDS[1]):
        manifest = h.ensure_noumi_case(h.DATA / "noumi", seed)
        manifests[f"noumi/{h.noumi_case_name(seed)}"] = manifest
    path = h.OUT / "case-manifests.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifests, indent=1, sort_keys=True) + "\n")
    print(f"generated/verified {len(manifests)} cases")


def phase_run(jobs=2):
    h.OUT.mkdir(parents=True, exist_ok=True)
    recorded = {h.record_key(record): record
                for record in h.read_records(RUNS)}
    todo = []
    for arm, panel, seed in tasks():
        case = case_for(panel, seed)
        key = (arm, panel, case.name)
        if key in recorded:
            record = recorded[key]
            current = {rel: h.sha256_file(case / rel)
                       for rel in ("reads/R1.fastq.gz", "reads/R2.fastq.gz")}
            if (current == record["reads_sha256"]
                    and record["binary_sha256"] == h.sha256_file(BIN[arm])):
                continue
        todo.append((arm, panel, seed))
    print(f"run: {len(todo)} pending, {len(recorded)} recorded")
    lock = threading.Lock()

    def execute(task):
        arm, panel, seed = task
        case = case_for(panel, seed)
        output = h.OUT / arm / panel / f"{case.name}.fasta"
        log_path = h.OUT / "logs" / arm / panel / f"{case.name}.log"
        record = h.run_arm(BIN[arm], case, output, log_path)
        record.update({"arm": arm, "panel": panel, "seed": seed})
        with lock:
            h.append_record(RUNS, record)
        return record

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for record in pool.map(execute, todo):
            print(f"  {record['arm']:5s} {record['panel']:18s} "
                  f"{record['case']:34s} rc={record['rc']} "
                  f"{record['elapsed_seconds']:8.3f}s "
                  f"{record['output_sha256']}")
    return all(record["rc"] == 0 for record in h.read_records(RUNS))


def phase_seal():
    records = h.read_records(RUNS)
    expected = {(arm, panel, case_for(panel, seed).name)
                for arm, panel, seed in tasks()}
    got = {h.record_key(record) for record in records}
    missing = expected - got
    if missing:
        raise SystemExit(f"seal: missing arms {sorted(missing)}")
    lines = []
    for record in sorted(records, key=h.record_key):
        if record["rc"] != 0 or not record["output_sha256"]:
            raise SystemExit(f"seal: failed arm {h.record_key(record)}")
        path = h.OUT / record["arm"] / record["panel"] / f"{record['case']}.fasta"
        if h.sha256_file(path) != record["output_sha256"]:
            raise SystemExit(f"seal: digest mismatch {path}")
        lines.append(f"{record['output_sha256']}  {record['arm']}/"
                     f"{record['panel']}/{record['case']}.fasta")
    SEAL.write_text("\n".join(lines) + "\n")
    print(f"sealed {len(lines)} outputs")
    return True


def score_output(case, output):
    from benchmarks.expanded.pcr_jackpot_umi_molecule import canonical_kmers
    from benchmarks.expanded.score import read_fasta
    from benchmarks.raw_multitruth_alignment import score_panel
    case = Path(case)
    panel = h.readonly_truth(case)
    if len(panel) != 1:
        raise ValueError(f"expected one qualifying truth in {case}")
    truth = panel[0][1]
    contigs = read_fasta(output) if Path(output).is_file() else []
    result = score_panel(panel, contigs)
    truth_words = canonical_kmers(truth)
    covered = set()
    for contig in contigs:
        covered |= canonical_kmers(contig)
    return {"score": result["score"],
            "fraction": result["per_truth"][panel[0][0]]["fraction"],
            "contig_count": len(contigs),
            "max_contig_len": max((len(c) for c in contigs), default=0),
            "truth31_union_recovery": (
                len(truth_words & covered) / len(truth_words)
                if truth_words else 0.0)}


def copy_scale(case):
    """Per-molecule pair counts: an upper bound on any placement's copies."""
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    labels = json.loads((case / manifest["molecule_labels_file"]).read_text())
    counts = {}
    for pair in labels["pairs"]:
        counts[pair["molecule"]] = counts.get(pair["molecule"], 0) + 1
    values = sorted(counts.values())
    if not values:
        return {"median": 0, "max": 0}
    return {"median": values[len(values) // 2], "max": values[-1]}


def phase_score():
    summary = {}
    for panel, (_root, _pool, molecules, pairs, seeds, arms) in PANELS.items():
        for seed in seeds:
            name = h.case_name(_pool, molecules, seed)
            case = case_for(panel, seed)
            entry = {"panel": panel, "seed": seed, "molecules": molecules,
                     "pairs": pairs, "copy_scale": copy_scale(case),
                     "arms": {}}
            for arm in arms:
                output = h.OUT / arm / panel / f"{name}.fasta"
                entry["arms"][arm] = score_output(case, output)
            off = entry["arms"]["off"]["score"]
            for arm, value in entry["arms"].items():
                value["delta"] = value["score"] - off
            summary[f"{panel}/{name}"] = entry
    for seed in (WIDTH_SEEDS[0], WIDTH_SEEDS[1]):
        name = h.noumi_case_name(seed)
        case = h.DATA / "noumi" / name
        entry = {"panel": "noumi", "seed": seed, "arms": {}}
        for arm in ("off", "on64"):
            output = h.OUT / arm / "noumi" / f"{name}.fasta"
            entry["arms"][arm] = score_output(case, output)
        summary[f"noumi/{name}"] = entry
    SUMMARY.write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    print(f"scored {len(summary)} cases into {SUMMARY}")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("pins", "generate", "run", "seal",
                                         "score", "all"))
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    phases = (("pins", "generate", "run", "seal", "score")
              if args.phase == "all" else (args.phase,))
    for phase in phases:
        if phase == "pins" and not phase_pins():
            return 1
        if phase == "generate":
            phase_generate()
        if phase == "run" and not phase_run(args.jobs):
            return 1
        if phase == "seal":
            phase_seal()
        if phase == "score":
            phase_score()
    return 0


if __name__ == "__main__":
    sys.exit(main())
