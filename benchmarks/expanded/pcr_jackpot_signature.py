"""Matched native-only experiment for read-only fragment signatures.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed or UMI argument. This is benchmark analysis of a default-off experiment
feature, not an integrated MiCall panel.
"""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_molecule import clear_partial, run_arm, seal_outputs
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

SEEDS = tuple(range(1400, 1408))
DENSE_MOLECULES = 520
POOLS = {
    "clonal": {"gen": "clonal", "pairs": 10000, "molecules": 1},
    "jackpot": {"gen": "jackpot", "pairs": 10000, "molecules": 13},
    "independent": {"gen": "independent", "pairs": 13, "molecules": 13},
    "coordinate-collision": {"gen": "coordinate-collision", "pairs": 2000,
                             "molecules": 2},
    "umi-collision": {"gen": "umi-collision", "pairs": 2000, "molecules": 2},
    "umi-error": {"gen": "umi-error", "pairs": 2000, "molecules": 1},
    "jackpot-dense": {"gen": "jackpot", "pairs": 20000,
                      "molecules": DENSE_MOLECULES},
    "independent-dense": {"gen": "independent", "pairs": DENSE_MOLECULES,
                          "molecules": DENSE_MOLECULES},
}
ARMS = ("off", "on")
SAFE_POOLS = ("independent", "independent-dense", "jackpot-dense", "umi-error")
PREDECLARATION_SHA256 = "65178ab23ccbff8bcba727d754622a49e4aa516ee5577c1d66a024ba3269f683"


def case_name(pool, seed):
    spec = POOLS[pool]
    stem = f"pcr_jackpot-{spec['gen']}"
    if spec["molecules"] == 13:
        return f"{stem}-s{seed:03d}"
    return f"{stem}-m{spec['molecules']}-s{seed:03d}"


def expected_total(spec):
    return spec["molecules"] if spec["gen"] == "independent" else spec["pairs"]


def ensure_case(data_root, pool, seed):
    spec = POOLS[pool]
    case = Path(data_root) / case_name(pool, seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {
            "synthetic_mode": PCR_JACKPOT_UMI_MODE,
            "umi_pool": spec["gen"],
            "seed": seed,
            "pairs": expected_total(spec),
            "umi_molecule_count": spec["molecules"],
        }
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
        if manifest.get("umi_insert_range") is not None:
            raise ValueError(f"existing case has an insert range: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, spec["pairs"],
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=spec["gen"],
            umi_molecules=spec["molecules"])
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def strip_umi(source, target):
    """Copy one UMI case with every UB:Z token removed, reads unchanged."""
    target = Path(target)
    if (target / "manifest.json").is_file():
        return target
    clear_partial(target)
    (target / "reads").mkdir(parents=True)
    digests = {}
    for mate in ("R1", "R2"):
        old = source / "reads" / f"{mate}.fastq.gz"
        new = target / "reads" / f"{mate}.fastq.gz"
        result = subprocess.run(
            ["gzip", "-dc", str(old)], capture_output=True, check=True)
        lines = result.stdout.decode("ascii").splitlines()
        kept = []
        for index, line in enumerate(lines):
            if index % 4 == 0:
                line = " ".join(token for token in line.split()
                                if not token.startswith("UB:Z:"))
            kept.append(line)
        payload = ("\n".join(kept) + "\n").encode("ascii")
        new.write_bytes(subprocess.run(
            ["gzip", "-n", "-c"], input=payload, capture_output=True,
            check=True).stdout)
        digests[f"reads/{mate}.fastq.gz"] = fingerprint(new)
    (target / "manifest.json").write_text(json.dumps({
        "schema": "ivanka.expanded.pcr-jackpot-signature-strip.v1",
        "source": str(source), "sha256": digests,
    }, indent=2, sort_keys=True) + "\n")
    return target


def identity_case(data_root):
    source = ensure_case(data_root, "jackpot", SEEDS[0])
    target = Path(data_root) / "identity-stripped"
    return source, strip_umi(source, target)


def read_runs(path):
    records = {}
    if Path(path).is_file():
        for line in Path(path).read_text().splitlines():
            row = json.loads(line)
            records[(row["arm"], row["case"])] = row
    return records


def append_run(path, record):
    with Path(path).open("a") as stream:
        stream.write(json.dumps(record, sort_keys=True) + "\n")


def run_matrix(data_root, out_dir, binaries):
    cases = [(pool, case_name(pool, seed))
             for pool in POOLS for seed in SEEDS]
    _, stripped = identity_case(data_root)
    # The generated jackpot case is already an ON arm of the matrix; identity
    # compares that sealed output with the same reads stripped of UMI tokens.
    cases.append(("identity-stripped", stripped.name))
    runs_path = Path(out_dir) / "runs.jsonl"
    records = read_runs(runs_path)
    for arm in ARMS:
        binary = Path(binaries) / arm
        for pool, name in cases:
            if pool.startswith("identity-") and arm != "on":
                continue
            key = (arm, name)
            output = Path(out_dir) / arm / f"{name}.fasta"
            previous = records.get(key)
            if previous is not None:
                if not output.is_file() or fingerprint(output) != previous["sha256"]:
                    raise ValueError(f"sealed record does not match output: {key}")
                continue
            record = run_arm(binary, Path(data_root) / name, output,
                             Path(out_dir) / "logs" / f"{arm}-{name}.log")
            record.update({"arm": arm, "case": name, "pool": pool})
            append_run(runs_path, record)
            records[key] = record


def seal(out_dir, records):
    produced = {(arm, name): record for (arm, name), record in records.items()}
    seal_path = seal_outputs(out_dir, produced)
    if not seal_path.is_file():
        raise ValueError("seal was not written")
    return seal_path


def verify_seal(out_dir):
    seal = Path(out_dir) / "SEAL.sha256"
    for line in seal.read_text().splitlines():
        digest, relative = line.split("  ", 1)
        path = Path(out_dir) / relative
        if fingerprint(path) != digest:
            raise ValueError(f"sealed output changed: {path}")


def required_hits(values):
    return (7 * len(values) + 7) // 8


def suppressed(values, strict=False):
    hits = sum(value < 0 if strict else value <= 0 for value in values)
    return mean(values) <= -100 and hits >= required_hits(values)


def decide(deltas, identity_ok, arms_ok):
    reasons = []
    if not identity_ok:
        reasons.append("identity-failed")
    if not arms_ok:
        reasons.append("nonzero-arm-exit")
    if not suppressed(deltas["clonal"], strict=True):
        reasons.append("clonal-not-suppressed")
    if not suppressed(deltas["jackpot"]):
        reasons.append("jackpot-not-suppressed")
    if mean(deltas["independent"]) < -50:
        reasons.append("independent-regression")
    if mean(deltas["independent-dense"]) < -50:
        reasons.append("independent-dense-regression")
    if mean(deltas["jackpot-dense"]) < -50:
        reasons.append("jackpot-dense-regression")
    for pool in ("coordinate-collision", "umi-collision", "umi-error"):
        if mean(deltas[pool]) > 50:
            reasons.append(f"{pool}-profit")
    safe = [value for pool in SAFE_POOLS for value in deltas[pool]]
    if mean(safe) < -10:
        reasons.append("pooled-safe-mean-below-minus-10")
    return (not reasons, reasons)


def score(data_root, out_dir):
    verify_seal(out_dir)
    runs_path = Path(out_dir) / "runs.jsonl"
    records = read_runs(runs_path)
    per_case = []
    deltas = {pool: [] for pool in POOLS}
    for pool in POOLS:
        for seed in SEEDS:
            name = case_name(pool, seed)
            off = score_output(Path(data_root) / name,
                               Path(out_dir) / "off" / f"{name}.fasta")
            on = score_output(Path(data_root) / name,
                              Path(out_dir) / "on" / f"{name}.fasta")
            delta = on["score"] - off["score"]
            deltas[pool].append(delta)
            per_case.append({"pool": pool, "seed": seed, "off": off["score"],
                             "on": on["score"], "delta": delta})
    identity = {}
    for name in (case_name("jackpot", SEEDS[0]), "identity-stripped"):
        path = Path(out_dir) / "on" / f"{name}.fasta"
        identity[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    identity_ok = len(set(identity.values())) == 1
    arms_ok = all(row["rc"] == 0 for row in records.values())
    go, reasons = decide(deltas, identity_ok, arms_ok)
    summary = {
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "identity_sha256": identity, "identity_ok": identity_ok,
        "arms_ok": arms_ok, "arm_count": len(records),
        "pools": {pool: {"mean": mean(values),
                         "positive": sum(v > 0 for v in values),
                         "negative": sum(v < 0 for v in values),
                         "zero": sum(v == 0 for v in values)}
                  for pool, values in deltas.items()},
        "pooled_safe_mean": mean(
            [value for pool in SAFE_POOLS for value in deltas[pool]]),
        "go": go, "no_go_reasons": reasons,
    }
    (Path(out_dir) / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (Path(out_dir) / "per-case.json").write_text(
        json.dumps(per_case, indent=2, sort_keys=True) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--binaries", required=True)
    parser.add_argument("--phase", default="all",
                        choices=("generate", "run", "seal", "score", "all"))
    args = parser.parse_args()
    started = time.monotonic()
    if args.phase in ("generate", "all"):
        for pool in POOLS:
            for seed in SEEDS:
                ensure_case(args.data_root, pool, seed)
    if args.phase in ("run", "all"):
        run_matrix(args.data_root, args.out, args.binaries)
    if args.phase in ("seal", "all"):
        seal(args.out, read_runs(Path(args.out) / "runs.jsonl"))
    if args.phase in ("score", "all"):
        summary = score(args.data_root, args.out)
        print(json.dumps(summary, indent=2, sort_keys=True))
    print(f"elapsed_seconds={time.monotonic() - started:.1f}")


if __name__ == "__main__":
    main()
