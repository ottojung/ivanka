"""Matched native-only v8 experiment for the extension read-id/pair-index fix.

Phases are strictly ordered: generate the declared cases, run every arm with
reads only, seal all outputs by digest, and only then open the sealed truth for
post hoc canonical scoring. The assembler never receives a truth, label, seed,
audit or cap path. This is benchmark analysis of a default-off experiment
feature, not an integrated MiCall panel.

Implements PREDECLARATION-v8.md (sha256 d23486ec...). Nothing here may change
a threshold after an output exists.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

from benchmarks.expanded.score import read_fasta, reference_truths
from benchmarks.raw_multitruth_alignment import score_panel

from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

DENSE_SEEDS = tuple(range(8192, 8204))
INDEPENDENT_SEEDS = tuple(range(8204, 8216))
IDENTITY_SEED = 8216
CONTROL_SEED = 1082
THREADS = 6


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def case_name(seed, pool):
    if pool == "jackpot":
        return f"pcr_jackpot-jackpot-m520-s{seed:03d}"
    if pool == "independent":
        return f"pcr_jackpot-independent-m520-s{seed:03d}"
    return f"pcr_jackpot-s{seed:03d}"


def case_spec(pool):
    if pool == "jackpot":
        return {"gen": "jackpot", "pairs": 20000, "molecules": 520}
    if pool == "independent":
        return {"gen": "independent", "pairs": 520, "molecules": 520}
    return None


def clear_partial(case):
    """Remove a manifest-less case directory left by interrupted generation."""
    case = Path(case)
    if case.is_dir() and not (case / "manifest.json").is_file():
        shutil.rmtree(case)


def ensure_case(data_root, seed, pool):
    """Generate one declared case, or verify an existing one's read digests."""
    spec = case_spec(pool)
    case = Path(data_root) / case_name(seed, pool)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if spec is None:
            if manifest.get("synthetic_mode") is not None:
                raise ValueError(f"existing case is not the no-UMI case: {case}")
        else:
            declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE,
                        "umi_pool": spec["gen"], "seed": seed,
                        "pairs": spec["pairs"],
                        "umi_molecule_count": spec["molecules"]}
            for key, value in declared.items():
                if manifest.get(key) != value:
                    raise ValueError(f"existing case is not declared: {case}")
    else:
        clear_partial(case)
        if spec is None:
            manifest = generate_case(data_root, "pcr_jackpot", seed, 2000)
        else:
            manifest = generate_case(
                data_root, "pcr_jackpot", seed, spec["pairs"],
                umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=spec["gen"],
                umi_molecules=spec["molecules"])
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def run_arm(binary, case, output, log_path):
    """Run one native arm under the predeclared empty-environment limits."""
    started = time.monotonic()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Resolve the wrappers in the caller's environment: the arm itself runs
    # with an empty environment, where no PATH would find them.
    timeout = shutil.which("timeout")
    prlimit = shutil.which("prlimit")
    if timeout is None or prlimit is None:
        raise RuntimeError("timeout and prlimit are required")
    argv = [timeout, "2400", prlimit, "--as=4000000000", "--cpu=2400",
            str(binary),
            "--reads1", str(case / "reads" / "R1.fastq.gz"),
            "--reads2", str(case / "reads" / "R2.fastq.gz"),
            "--output", str(output)]
    result = subprocess.run(argv, env={}, capture_output=True, text=True,
                            check=False)
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).write_text(result.stderr + result.stdout)
    record = {"rc": result.returncode,
              "elapsed_seconds": round(time.monotonic() - started, 3),
              "stderr_sha256": sha256_bytes(Path(log_path).read_bytes())}
    if output.is_file():
        record["sha256"] = fingerprint(output)
        record["bytes"] = output.stat().st_size
    else:
        record["sha256"] = None
        record["bytes"] = 0
    return record


def seal_outputs(out_dir, records):
    """Digest every produced FASTA before any truth is opened."""
    lines = []
    for (arm, name), record in sorted(records.items()):
        if record["sha256"]:
            lines.append(f"{record['sha256']}  {arm}/{name}.fasta")
    seal = Path(out_dir) / "SEAL.sha256"
    seal.write_text("\n".join(lines) + "\n")
    return seal


def score_output(case, output):
    """Post hoc single-truth raw score plus union 31-mer diagnostic."""
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    if len(panel) != 1:
        raise ValueError(f"expected one qualifying truth in {case}")
    contigs = read_fasta(output) if Path(output).is_file() else []
    result = score_panel(panel, contigs)
    return {"score": result["score"],
            "fraction": result["per_truth"][panel[0][0]]["fraction"],
            "contig_count": len(contigs),
            "max_contig_len": max((len(c) for c in contigs), default=0)}


def decide(deltas, paired, integrity_ok, activity):
    """Binding G1-G5 rule of PREDECLARATION-v8.md."""
    reasons = []
    if not integrity_ok:
        reasons.append("G1-identity-or-integrity-failed")
    dense = deltas["dense"]
    if mean(dense) < -50 or min(dense) < -100:
        reasons.append("G2-fresh-dense-regression")
    differences = paired["dense"]
    if mean(differences) < 0 or min(differences) < -100:
        reasons.append("G3-worse-than-on64")
    independent = deltas["independent"]
    if (mean(independent) < 50 or min(independent) < 0
            or sum(value > 0 for value in independent) < 11):
        reasons.append("G4-independent-benefit-lost")
    if not activity:
        reasons.append("G5-fix-not-exercised-on-holdout")
    return (not reasons, reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on32-bin", type=Path, required=True)
    parser.add_argument("--fix-bin", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=THREADS)
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    binaries = {"base": args.base_bin, "off": args.off_bin,
                "on64": args.on64_bin, "on32": args.on32_bin,
                "fix": args.fix_bin}

    # Phase A: generate and run. Truth files stay sealed inside cases.
    cases = {}
    for seed in DENSE_SEEDS:
        cases[("dense", seed)] = ensure_case(args.data_root, seed, "jackpot")
    for seed in INDEPENDENT_SEEDS:
        cases[("independent", seed)] = ensure_case(args.data_root, seed,
                                                  "independent")
    cases[("identity", IDENTITY_SEED)] = ensure_case(args.data_root,
                                                    IDENTITY_SEED, "none")
    cases[("control", CONTROL_SEED)] = ensure_case(args.data_root,
                                                  CONTROL_SEED, "jackpot")
    (out_dir / "case-manifests.json").write_text(json.dumps(
        {f"{panel}/{seed}": json.loads((case / "manifest.json").read_text())
         for (panel, seed), case in sorted(cases.items())}, indent=1))

    plan = []
    for (panel, seed), case in sorted(cases.items()):
        arms = {"dense": ("off", "on64", "fix"),
                "independent": ("off", "on64", "fix"),
                "identity": ("base", "off", "fix"),
                "control": ("off", "on64", "on32", "fix")}[panel]
        for arm in arms:
            plan.append((arm, f"{panel}-{seed}", case))

    records = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            item = json.loads(line)
            records[(item["arm"], item["name"])] = item
    pending = []
    for arm, name, case in plan:
        existing = records.get((arm, name))
        output = out_dir / arm / f"{name}.fasta"
        if (existing and existing["rc"] == 0 and existing["sha256"]
                and output.is_file()
                and fingerprint(output) == existing["sha256"]):
            continue
        pending.append((arm, name, case))

    def execute(item):
        arm, name, case = item
        record = run_arm(binaries[arm], case, out_dir / arm / f"{name}.fasta",
                         out_dir / "logs" / arm / f"{name}.log")
        return arm, name, record

    # Every record is written as it completes, so an interruption resumes
    # from digest-verified arms and never repeats one.
    lock_lines = []
    with ThreadPoolExecutor(max_workers=args.threads) as pool:
        for arm, name, record in pool.map(execute, pending):
            records[(arm, name)] = record
            lock_lines.append(json.dumps({"arm": arm, "name": name,
                                          **record}, sort_keys=True))
            with records_path.open("a") as stream:
                stream.write(lock_lines[-1] + "\n")

    # Phase B: seal every output before scoring anything.
    seal = seal_outputs(out_dir, records)
    if not seal.is_file():
        raise SystemExit("no seal written")

    # Phase C: open truth only now, post hoc.
    scores = {}
    for (panel, seed), case in sorted(cases.items()):
        for arm in ("base", "off", "on64", "on32", "fix"):
            if (arm, f"{panel}-{seed}") in records:
                scores[(arm, f"{panel}-{seed}")] = score_output(
                    case, out_dir / arm / f"{panel}-{seed}.fasta")

    def delta(arm, panel, seed):
        return (scores[(arm, f"{panel}-{seed}")]["score"]
                - scores[("off", f"{panel}-{seed}")]["score"])

    deltas = {"dense": [delta("fix", "dense", s) for s in DENSE_SEEDS],
              "independent": [delta("fix", "independent", s)
                              for s in INDEPENDENT_SEEDS]}
    paired = {"dense": [delta("fix", "dense", s) - delta("on64", "dense", s)
                        for s in DENSE_SEEDS]}
    identity_ok = (
        all(records[(arm, f"identity-{IDENTITY_SEED}")]["rc"] == 0
            and records[(arm, f"identity-{IDENTITY_SEED}")]["bytes"] > 0
            for arm in ("base", "off", "fix"))
        and len({records[(arm, f"identity-{IDENTITY_SEED}")]["sha256"]
                 for arm in ("base", "off", "fix")}) == 1)
    arms_ok = all((arm, name) in records and records[(arm, name)]["rc"] == 0
                  for arm, name, _ in plan)
    seal_ok = subprocess.run(["sha256sum", "-c", "SEAL.sha256"],
                             cwd=out_dir, capture_output=True, text=True,
                             check=False).returncode == 0
    lines = [json.loads(line) for line in records_path.read_text().splitlines()]
    unique_ok = len({(line["arm"], line["name"]) for line in lines}) == len(lines)
    integrity_ok = identity_ok and arms_ok and seal_ok and unique_ok
    activity = any(
        records[("fix", f"{panel}-{seed}")]["sha256"]
        != records[("on64", f"{panel}-{seed}")]["sha256"]
        for panel, seeds in (("dense", DENSE_SEEDS),
                             ("independent", INDEPENDENT_SEEDS))
        for seed in seeds)
    go, reasons = decide(deltas, paired, integrity_ok, activity)
    summary = {
        "predeclaration_sha256":
            "d23486ec01d472437f8d1279b07f57592349be295f1c8fcece403d33a51ab7dd",
        "deltas": deltas, "paired_dense": paired,
        "identity_ok": identity_ok, "arms_ok": arms_ok, "seal_ok": seal_ok,
        "unique_ok": unique_ok, "activity": activity,
        "go": go, "reasons": reasons,
        "control": {arm: delta(arm, "control", CONTROL_SEED)
                    for arm in ("on32", "on64", "fix")},
        "scores": {f"{arm}/{name}": value
                   for (arm, name), value in sorted(scores.items())},
        "records": {f"{arm}/{name}": value
                    for (arm, name), value in sorted(records.items())},
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({key: summary[key] for key in
                      ("go", "reasons", "identity_ok", "activity", "control",
                       "deltas", "paired_dense")}, indent=1))


if __name__ == "__main__":
    main()
