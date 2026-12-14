#!/usr/bin/env python3
"""Declared H-REP/H-CONTENT discriminator for the cap-64 dense-jackpot delta.

Phases are strictly ordered: generate/verify cases, run every assembler arm
with reads only, seal every output by sha256, and only then open truth for
scoring. Implements /workspace/jHSOjYa3-x0Ksvf-jackpot-20261214/evidence/
PREDECLARATION.md (sha256 c8b0c812...) exactly.
"""
import argparse
import hashlib
import json
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path
from statistics import mean

REPO = Path("/workspace/jHSOjYa3-x0Ksvf-jackpot-20261214/ivanka")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.score import read_fasta, reference_truths  # noqa: E402
from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, fingerprint, generate_case)
from benchmarks.raw_multitruth_alignment import score_panel  # noqa: E402

PREDECLARATION_SHA256 = (
    "c8b0c812b9790e6d436067fb184232d2df1996bef38fabcc12de85b0537da7f9")
FRESH_SEEDS = tuple(range(18000, 18064))
TARGET = 1082
CONTROL = 1083
MOLECULES = 520
PAIRS = 20000
ON16_SEEDS = (TARGET,) + FRESH_SEEDS[:8]
ON128_SEEDS = (TARGET, CONTROL)
SEALED_1082_OFF = "d904e6093f6f1e96beb570faf9140deb9e0b053794be257343f63f670be81367"
SEALED_1082_ON64 = "cf8754ac56aac02a08d14b6286579012b76fd40734744cba807303ec9cb82a31"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def case_name(seed):
    return f"pcr_jackpot-jackpot-m{MOLECULES}-s{seed:03d}"


def clear_partial(case):
    if case.is_dir() and not (case / "manifest.json").is_file():
        shutil.rmtree(case)


def ensure_case(data_root, seed):
    case = Path(data_root) / case_name(seed)
    if (case / "manifest.json").is_file():
        manifest = json.loads((case / "manifest.json").read_text())
        declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE,
                    "umi_pool": "jackpot", "seed": seed,
                    "pairs": PAIRS, "umi_molecule_count": MOLECULES}
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not declared: {case}")
        if manifest.get("umi_insert_range") is not None:
            raise ValueError(f"existing case has an insert range: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(data_root, "pcr_jackpot", seed, PAIRS,
                                 umi_mode=PCR_JACKPOT_UMI_MODE,
                                 umi_pool="jackpot",
                                 umi_molecules=MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (4_000_000_000, 4_000_000_000))
    resource.setrlimit(resource.RLIMIT_CPU, (2400, 2400))


def run_arm(binary, case, output, log_path):
    started = time.monotonic()
    output.parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [str(binary), "--reads1", str(case / "reads" / "R1.fastq.gz"),
         "--reads2", str(case / "reads" / "R2.fastq.gz"),
         "--output", str(output)],
        env={}, capture_output=True, text=True, check=False,
        timeout=900, preexec_fn=limits)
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
    lines = [f"{record['sha256']}  {arm}/{name}.fasta"
             for (arm, name), record in sorted(records.items())
             if record["sha256"]]
    seal = Path(out_dir) / "SEAL.sha256"
    seal.write_text("\n".join(lines) + "\n")
    return seal


def canonical_kmers(sequence, k=31):
    words = set()
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) <= set("ACGT"):
            rc = word.translate(str.maketrans("ACGT", "TGCA"))[::-1]
            words.add(min(word, rc))
    return words


def score_contigs(panel, contigs):
    if not contigs:
        return 0.0
    return score_panel(panel, contigs)["score"]


def truth31(panel, contigs):
    truth_words = canonical_kmers(panel[0][1])
    covered = set()
    for contig in contigs:
        covered |= canonical_kmers(contig)
    return len(truth_words & covered) / len(truth_words)


def classify(case_row):
    """Predeclared per-case classification (non-zero cases only)."""
    if abs(case_row["d_lin"]) <= 50:
        return "ZERO"
    if (case_row["truth31_on"] >= case_row["truth31_off"] - 0.001
            and case_row["d_circ"] >= -50):
        return "REPRESENTATION"
    if (case_row["truth31_on"] < case_row["truth31_off"] - 0.005
            or case_row["d_circ"] <= -100):
        return "CONTENT"
    return "AMBIGUOUS"


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return [max(0.0, centre - half), min(1.0, centre + half)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    binaries = {arm: args.bin_dir / f"ivanka-{arm}"
                for arm in ("off", "on64", "on128", "on16")}
    binary_digests = {arm: fingerprint(path)
                      for arm, path in binaries.items()}
    started = time.monotonic()

    # Phase A: generate and run, truth stays sealed inside cases.
    seeds = FRESH_SEEDS + (TARGET, CONTROL)
    cases = {seed: ensure_case(args.data_root, seed) for seed in seeds}
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in cases.values()}
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

    declared = []
    for seed in seeds:
        declared += [("off", seed), ("on64", seed)]
    for seed in ON128_SEEDS:
        declared += [("on128", seed)]
    for seed in ON16_SEEDS:
        declared += [("on16", seed)]

    records = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            row = json.loads(line)
            output = out_dir / row["arm"] / f"{row['name']}.fasta"
            record = row["record"]
            if (output.is_file() and record["sha256"]
                    and fingerprint(output) == record["sha256"]):
                records[(row["arm"], row["name"])] = record

    def run(arm, seed):
        name = case_name(seed)
        if (arm, name) in records:
            return
        record = run_arm(binaries[arm], cases[seed],
                         out_dir / arm / f"{name}.fasta",
                         out_dir / "logs" / arm / f"{name}.log")
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    for arm, seed in declared:
        run(arm, seed)

    # Phase B: seal every output before any truth is opened.
    seal_outputs(out_dir, records)

    # Phase C: identity comparisons on digests only.
    def digest(arm, seed):
        return records[(arm, case_name(seed))]["sha256"]

    identity = {
        "off_1082_matches_sealed": digest("off", TARGET) == SEALED_1082_OFF,
        "on64_1082_matches_sealed": digest("on64", TARGET) == SEALED_1082_ON64,
        "on128_equals_on64_1082": digest("on128", TARGET) == digest("on64", TARGET),
        "on128_equals_on64_1083": digest("on128", CONTROL) == digest("on64", CONTROL),
        "off_1082_digest": digest("off", TARGET),
        "on64_1082_digest": digest("on64", TARGET),
    }
    arms_ok = all(record["rc"] == 0 for record in records.values())
    unique_records = len(records) == len(declared)

    # Phase D: open truth post hoc and score.
    rows = []
    for seed in seeds:
        case = cases[seed]
        manifest = json.loads((case / "manifest.json").read_text())
        panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
        if len(panel) != 1:
            raise ValueError("expected one qualifying truth")
        contigs = {}
        for arm in ("off", "on64"):
            path = out_dir / arm / f"{case_name(seed)}.fasta"
            contigs[arm] = read_fasta(path) if path.is_file() else []
        off, on = contigs["off"], contigs["on64"]
        row = {
            "seed": seed, "case": case_name(seed), "fresh": seed in FRESH_SEEDS,
            "score_off": score_contigs(panel, off),
            "score_on": score_contigs(panel, on),
            "score_off_circular": score_contigs(panel, [c + c for c in off]),
            "score_on_circular": score_contigs(panel, [c + c for c in on]),
            "truth31_off": truth31(panel, off),
            "truth31_on": truth31(panel, on),
        }
        row["d_lin"] = row["score_on"] - row["score_off"]
        row["d_circ"] = row["score_on_circular"] - row["score_off_circular"]
        row["classification"] = classify(row)
        rows.append(row)

    # In-silico metric controls on the sealed 1082 OFF contig.
    case = cases[TARGET]
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    off = read_fasta(out_dir / "off" / f"{case_name(TARGET)}.fasta")[0]
    base_lin = score_contigs(panel, [off])
    base_circ = score_contigs(panel, [off + off])
    controls = {"base_lin": base_lin, "base_circ": base_circ}
    for label, fraction in (("rotate_third", 1 / 3), ("rotate_two_thirds", 2 / 3)):
        r = int(len(off) * fraction)
        rot = off[r:] + off[:r]
        controls[label] = {
            "offset": r,
            "d_lin": score_contigs(panel, [rot]) - base_lin,
            "d_circ": score_contigs(panel, [rot + rot]) - base_circ,
        }
    deleted = off[:2000] + off[3000:]
    controls["delete_2000_3000"] = {
        "d_lin": score_contigs(panel, [deleted]) - base_lin,
        "d_circ": score_contigs(panel, [deleted + deleted]) - base_circ,
    }

    # Binding decision exactly as predeclared.
    nonzero = [row for row in rows if abs(row["d_lin"]) > 50]
    fresh_nonzero = [row for row in nonzero if row["fresh"]]
    g1 = (arms_ok and unique_records and all(identity[k] for k in (
        "off_1082_matches_sealed", "on64_1082_matches_sealed",
        "on128_equals_on64_1082", "on128_equals_on64_1083"))
        and next(row for row in rows if row["seed"] == CONTROL)["d_lin"] == 0)
    g2 = (controls["rotate_third"]["d_circ"] >= -50
          and controls["rotate_two_thirds"]["d_circ"] >= -50
          and controls["delete_2000_3000"]["d_circ"] <= -900)
    g3 = len(fresh_nonzero) >= 2
    g4 = all(row["classification"] == "REPRESENTATION" for row in nonzero)
    go = g1 and g2 and g3 and g4
    if any(row["classification"] == "CONTENT" for row in nonzero):
        verdict = "H-REP-REJECTED"
    elif not g2:
        verdict = "INCONCLUSIVE-METRIC-CONTROLS"
    elif not g3:
        verdict = "INCONCLUSIVE-UNDERPOWERED"
    elif go:
        verdict = "GO-H-REP"
    else:
        verdict = "NO-GO"

    summary = {
        "schema": "ivanka.x0Ksvf-jackpot-representation.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "base_commit": "b78b17df4952137f083ee7e81e422a1f4582ceee",
        "origin_main": "f5aed9fdffcaa33b6e71a0d79a389e53aa41fbee",
        "fresh_seeds": list(FRESH_SEEDS), "target": TARGET, "control": CONTROL,
        "molecules": MOLECULES, "pairs": PAIRS,
        "binaries": {arm: {"path": str(path), "sha256": binary_digests[arm]}
                     for arm, path in binaries.items()},
        "arms": len(declared), "arms_ok": arms_ok,
        "unique_records": unique_records, "identity": identity,
        "cases": rows,
        "metric_controls": controls,
        "nonzero_cases": len(nonzero), "fresh_nonzero": len(fresh_nonzero),
        "fresh_nonzero_rate": len(fresh_nonzero) / len(FRESH_SEEDS),
        "fresh_nonzero_wilson95": wilson(len(fresh_nonzero), len(FRESH_SEEDS)),
        "gates": {"G1_integrity": g1, "G2_metric_controls": g2,
                  "G3_power": g3, "G4_representation": g4},
        "go": go, "verdict": verdict,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out_dir / "verdict.json").write_text(
        json.dumps({"verdict": verdict, "gates": summary["gates"],
                    "go": go}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"verdict": verdict, "gates": summary["gates"],
                      "nonzero": len(nonzero), "fresh_nonzero": len(fresh_nonzero),
                      "elapsed": summary["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
