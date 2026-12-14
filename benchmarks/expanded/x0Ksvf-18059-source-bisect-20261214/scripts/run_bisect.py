#!/usr/bin/env python3
"""Declared 18059 source bisection arms.

Implements evidence/PREDECLARATION-bisect.md
(sha256 cc896a3c6526260fbaf573341e43132c5821e9e0132476f7a6ea6801abc24e84).

Phases: run every declared arm with reads only and an empty environment, seal
every output by sha256, and only then open truth for scoring. No source edit.
"""
import argparse
import hashlib
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/workspace/3pk6FRXtH91v8xmwgAfXDq-gasped-x0Ksvf-source-bisect-20261214")
REPO = ROOT / "arms" / "360fa1e0"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.score import read_fasta, reference_truths  # noqa: E402
from benchmarks.raw_multitruth_alignment import score_panel  # noqa: E402

COMMITS = ("b78b17df", "532702ca", "e6077b08", "02aa0a2e", "c8b48215", "360fa1e0")
DENSE = 18059
ZERO = 1083


def case_name(seed):
    return f"pcr_jackpot-jackpot-m520-s{seed:03d}"


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (4_000_000_000, 4_000_000_000))
    resource.setrlimit(resource.RLIMIT_CPU, (2400, 2400))


def run_arm(binary, case, output, log_path):
    started = time.monotonic()
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [str(binary), "--reads1", str(case / "reads" / "R1.fastq.gz"),
         "--reads2", str(case / "reads" / "R2.fastq.gz"),
         "--output", str(output)],
        env={}, capture_output=True, text=True, check=False,
        timeout=900, preexec_fn=limits)
    log_path.write_text(result.stderr + result.stdout)
    record = {"rc": result.returncode,
              "elapsed_seconds": round(time.monotonic() - started, 3),
              "stderr_sha256": hashlib.sha256(log_path.read_bytes()).hexdigest()}
    if output.is_file():
        record["sha256"] = fingerprint(output)
        record["bytes"] = output.stat().st_size
    else:
        record["sha256"] = None
        record["bytes"] = 0
    return record


def seal_outputs(out_dir, records):
    lines = [f"{record['sha256']}  {key.split(':')[0]}/{key.split(':', 1)[1]}.fasta"
             for key, record in sorted(records.items()) if record["sha256"]]
    seal = out_dir / "SEAL.sha256"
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


def truth31(panel, contigs):
    truth_words = canonical_kmers(panel[0][1])
    covered = set()
    for contig in contigs:
        covered |= canonical_kmers(contig)
    return len(truth_words & covered) / len(truth_words)


def score(panel, contigs):
    return score_panel(panel, contigs)["score"] if contigs else 0.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "out")
    parser.add_argument("--bin-dir", type=Path, default=ROOT / "evidence" / "bin")
    parser.add_argument("--data-root", type=Path, default=ROOT / "data")
    parser.add_argument("--contingent-off", default=None,
                        help="commit at which to run the contingent OFF arm")
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    declared = [(c, "on64", DENSE) for c in COMMITS]
    declared += [("b78b17df", "off", DENSE), ("360fa1e0", "off", DENSE)]
    if args.contingent_off:
        declared.append((args.contingent_off, "off", DENSE))
    for seed in (DENSE, ZERO):
        for c in ("b78b17df", "360fa1e0"):
            if seed == ZERO:
                declared += [(c, "off", seed), (c, "on64", seed)]

    cases = {seed: args.data_root / case_name(seed) for seed in (DENSE, ZERO)}
    records = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            row = json.loads(line)
            key = row["key"]
            commit, arm = key.split(":")[0].rsplit("-", 1)
            name = key.split(":", 1)[1]
            output = out_dir / f"{commit}-{arm}" / f"{name}.fasta"
            record = row["record"]
            if (output.is_file() and record["sha256"]
                    and fingerprint(output) == record["sha256"]):
                records[key] = record

    for commit, arm, seed in declared:
        key = f"{commit}-{arm}:{case_name(seed)}"
        if key in records:
            continue
        binary = args.bin_dir / f"ivanka-{commit}-{arm}"
        record = run_arm(binary, cases[seed],
                         out_dir / f"{commit}-{arm}" / f"{case_name(seed)}.fasta",
                         out_dir / "logs" / f"{commit}-{arm}" / f"{case_name(seed)}.log")
        records[key] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"key": key, "record": record},
                                    sort_keys=True) + "\n")

    seal = seal_outputs(out_dir, records)
    seal_ok = subprocess.run(["sha256sum", "-c", seal.name], cwd=out_dir,
                             capture_output=True, text=True).returncode == 0
    arms_ok = all(r["rc"] == 0 and r["sha256"] for r in records.values())
    unique = len(records) == len(declared)

    # Truth is opened only after the seal above.
    panels = {}
    for seed, case in cases.items():
        manifest = json.loads((case / "manifest.json").read_text())
        panels[seed] = reference_truths(manifest,
                                        case / manifest["hidden_truth_file"])

    def contigs(commit, arm, seed):
        path = out_dir / f"{commit}-{arm}" / f"{case_name(seed)}.fasta"
        return read_fasta(path) if path.is_file() else []

    off_panel = panels[DENSE]
    off = contigs("b78b17df", "off", DENSE)
    off_score = score(off_panel, off)
    off_circ = score(off_panel, [c + c for c in off])

    target = {}
    for commit in COMMITS:
        cs = contigs(commit, "on64", DENSE)
        row = {"case": case_name(DENSE), "commit": commit,
               "output_sha256": records[f"{commit}-on64:{case_name(DENSE)}"]["sha256"],
               "score": score(off_panel, cs), "truth31": truth31(off_panel, cs),
               "contigs": len(cs), "max_contig": max((len(c) for c in cs), default=0)}
        row["d_lin"] = row["score"] - off_score
        row["d_circ"] = (score(off_panel, [c + c for c in cs]) - off_circ)
        target[commit] = row
    # Same-commit OFF deltas where an OFF arm exists, for V3 and the descriptor.
    off_checks = {}
    for commit in ("b78b17df", "360fa1e0") + (
            (args.contingent_off,) if args.contingent_off else ()):
        cs = contigs(commit, "off", DENSE)
        off_checks[commit] = {
            "output_sha256": records[f"{commit}-off:{case_name(DENSE)}"]["sha256"],
            "score": score(off_panel, cs), "truth31": truth31(off_panel, cs)}
        off_checks[commit]["equals_b78b17df"] = (
            off_checks[commit]["output_sha256"]
            == off_checks["b78b17df"]["output_sha256"])

    zero = {}
    for commit in ("b78b17df", "360fa1e0"):
        panel = panels[ZERO]
        o = contigs(commit, "off", ZERO)
        n = contigs(commit, "on64", ZERO)
        zero[commit] = {"off_score": score(panel, o), "on64_score": score(panel, n),
                        "off_truth31": truth31(panel, o),
                        "on64_truth31": truth31(panel, n)}

    reference = target["b78b17df"]
    v2 = (abs(reference["truth31"] - 0.948088) <= 5e-7
          and abs(reference["d_circ"] - (-337.25)) <= 0.01)
    # A transition is a boundary between adjacent commits in S, not every
    # commit that differs from the baseline.
    transitions = [COMMITS[i] for i in range(1, len(COMMITS))
                   if (target[COMMITS[i]]["output_sha256"]
                       != target[COMMITS[i - 1]]["output_sha256"])]
    if not (seal_ok and arms_ok and unique):
        verdict = "INVALID"
    elif not v2:
        verdict = "INCONCLUSIVE"
    elif not all(v["equals_b78b17df"] for v in off_checks.values()):
        verdict = "INVALID"
    elif len(transitions) == 1:
        verdict = "BISECTED"
    elif len(transitions) > 1:
        verdict = "MULTIPLE-TRANSITIONS"
    else:
        verdict = "INVALID"

    summary = {
        "predeclaration_sha256": "cc896a3c6526260fbaf573341e43132c5821e9e0132476f7a6ea6801abc24e84",
        "commits": list(COMMITS), "arms": len(declared), "distinct_arms": len(records),
        "seal_ok": seal_ok, "arms_ok": arms_ok, "unique_records": unique,
        "V2_prior_reproduced": v2, "V3_off_identical": all(
            v["equals_b78b17df"] for v in off_checks.values()),
        "transitions": transitions, "first_transition": transitions[0] if transitions else None,
        "verdict": verdict, "target": target, "off_checks": off_checks,
        "zero_control": zero,
        "binary_sha256": {f"{c}-{a}": fingerprint(args.bin_dir / f"ivanka-{c}-{a}")
                          for c, a in [(c, "on64") for c in COMMITS]
                          + [(c, "off") for c in ("b78b17df", "360fa1e0")
                             + ((args.contingent_off,) if args.contingent_off else ())]},
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: summary[k] for k in (
        "verdict", "transitions", "first_transition", "V2_prior_reproduced",
        "V3_off_identical", "seal_ok", "arms_ok", "unique_records", "arms")}, indent=1))
    return 0 if verdict in ("BISECTED", "MULTIPLE-TRANSITIONS") else 1


if __name__ == "__main__":
    sys.exit(main())
