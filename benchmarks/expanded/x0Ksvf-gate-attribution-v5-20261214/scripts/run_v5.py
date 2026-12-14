#!/usr/bin/env python3
"""Declared v5 gate-attribution matrix for the dense-jackpot cap-64 changes.

Phases are strictly ordered: generate/verify cases, run every declared arm with
reads only, seal every output by sha256, and only then open truth for scoring.
Implements /workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/evidence/
PREDECLARATION-v5.md (sha256 2eb06f11...).
"""
import argparse
import hashlib
import json
import resource
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from statistics import mean

REPO = Path("/workspace/LLXPfRzJ-x0Ksvf-jackpot-v5-20261214/ivanka")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.score import read_fasta, reference_truths  # noqa: E402
from benchmarks.expanded.synthetic import fingerprint  # noqa: E402
from benchmarks.raw_multitruth_alignment import score_panel  # noqa: E402

PREDECLARATION_SHA256 = (
    "2eb06f1187e7715481c2d56cc10d9da5962dd7cedb139e5c3e6436c1f99fd5dd")
MOLECULES = 520
DENSE = tuple(range(22000, 22016))
INDEPENDENT = (22016, 22017)
CLONAL = (22018, 22019)
NOUMI = (22020, 22021)
DENSE_ARMS = ("off", "on64", "us", "ue", "trace", "on128")
CONTROL_ARMS = ("off", "on64")
BINARY_SHA256 = {
    "off": "19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a",
    "on64": "f95e23b46de524164dfdfffb24a220a3331bdf8279b5702f899dccc928ed55d4",
    "us": "86ee7468eaed05af18cd07671a195f22323332c9b7fb1a098929f5c8bee133b9",
    "ue": "94126e3e991d9a567abfaa300ce9ec8208985b53a50c606ec043e0c4de0f6d26",
    "trace": "e2075c7d8106a3e09a9bc61b55d6affb02f6304b512cf847b797491c4c3a5c65",
    "on128": "81fc90ef26076e92a61b1922e73aff6d797bb0036ba394cbbdc2f2ff3bb8f20f",
}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def case_name(kind, seed):
    if kind == "dense":
        return f"pcr_jackpot-jackpot-m{MOLECULES}-s{seed:03d}"
    if kind == "independent":
        return f"pcr_jackpot-independent-m{MOLECULES}-s{seed:03d}"
    if kind == "clonal":
        return f"pcr_jackpot-clonal-m{MOLECULES}-s{seed:03d}"
    return f"pcr_jackpot-s{seed:03d}"


KINDS = ([("dense", seed) for seed in DENSE]
         + [("independent", seed) for seed in INDEPENDENT]
         + [("clonal", seed) for seed in CLONAL]
         + [("noumi", seed) for seed in NOUMI])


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


def parse_trace(path):
    counts = {}
    maxcopies = 0
    lines = 0
    if Path(path).is_file():
        for line in Path(path).read_text().splitlines():
            match = re.match(r"^(SEEDDEC|EXTDEC) ", line)
            if match:
                gate = match.group(1)
                reason = re.search(r"reason=(\w+)", line).group(1)
                copies = int(re.search(r"maxcopies=(\d+)", line).group(1))
                counts[f"{gate}:{reason}"] = counts.get(f"{gate}:{reason}", 0) + 1
                maxcopies = max(maxcopies, copies)
                lines += 1
    return {"records": lines, "maxcopies": maxcopies,
            "by_gate_reason": dict(sorted(counts.items()))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    binaries = {arm: args.bin_dir / f"ivanka-{arm}"
                for arm in DENSE_ARMS}
    binary_digests = {arm: fingerprint(path) for arm, path in binaries.items()}
    started = time.monotonic()

    # Phase A0: generate cases one process per case.
    cases = {}
    for kind, seed in KINDS:
        case = args.data_root / case_name(kind, seed)
        if not (case / "manifest.json").is_file():
            if case.is_dir():
                shutil.rmtree(case)
            subprocess.run([sys.executable, str(Path(__file__).with_name(
                "gen_case.py")), kind, str(seed), str(args.data_root)],
                check=True)
        cases[(kind, seed)] = case
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in cases.values()}
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

    declared = []
    for seed in DENSE:
        declared += [(arm, "dense", seed) for arm in DENSE_ARMS]
    for kind, seeds in (("independent", INDEPENDENT), ("clonal", CLONAL),
                        ("noumi", NOUMI)):
        for seed in seeds:
            declared += [(arm, kind, seed) for arm in CONTROL_ARMS]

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

    def run(arm, kind, seed):
        name = case_name(kind, seed)
        if (arm, name) in records:
            return
        record = run_arm(binaries[arm], cases[(kind, seed)],
                         out_dir / arm / f"{name}.fasta",
                         out_dir / "logs" / arm / f"{name}.log")
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    for arm, kind, seed in declared:
        run(arm, kind, seed)

    # Phase B: seal every output before any truth is opened.
    seal_outputs(out_dir, records)

    arms_ok = all(record["rc"] == 0 and record["sha256"]
                  for record in records.values())
    unique_records = len(records) == len(declared)

    # Phase C: identity comparisons on digests only.
    def digest(arm, kind, seed):
        return records[(arm, case_name(kind, seed))]["sha256"]

    identity = {
        "binary_hashes_match": binary_digests == BINARY_SHA256,
        "binary_digests": binary_digests,
        "trace_equals_on64": {seed: digest("trace", "dense", seed)
                              == digest("on64", "dense", seed)
                              for seed in DENSE},
        "noumi_off_equals_on64": {seed: digest("off", "noumi", seed)
                                  == digest("on64", "noumi", seed)
                                  for seed in NOUMI},
    }

    # Phase D: open truth post hoc and score.
    rows = []
    for kind, seed in KINDS:
        case = cases[(kind, seed)]
        manifest = json.loads((case / "manifest.json").read_text())
        panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
        if len(panel) != 1:
            raise ValueError("expected one qualifying truth")
        arms = DENSE_ARMS if kind == "dense" else CONTROL_ARMS
        row = {"seed": seed, "kind": kind, "case": case_name(kind, seed),
               "truth_length": len(panel[0][1])}
        contigs = {}
        for arm in arms:
            path = out_dir / arm / f"{case_name(kind, seed)}.fasta"
            contigs[arm] = read_fasta(path) if path.is_file() else []
            row[f"score_{arm}"] = score_contigs(panel, contigs[arm])
            row[f"truth31_{arm}"] = truth31(panel, contigs[arm])
            row[f"d_arm_{arm}"] = row[f"score_{arm}"] - row["score_off"]
            row[f"L_{arm}"] = row["truth31_off"] - row[f"truth31_{arm}"]
        if kind == "dense":
            row["d_circ_on64"] = (
                score_contigs(panel, [c + c for c in contigs["on64"]])
                - score_contigs(panel, [c + c for c in contigs["off"]]))
            row["cap_bound"] = digest("on128", kind, seed) != digest(
                "on64", kind, seed)
            trace = parse_trace(out_dir / "logs" / "trace" /
                                f"{case_name(kind, seed)}.log")
            row["trace"] = trace
            row["truth_losing"] = row["L_on64"] > 0
            row["degenerate"] = row["truth31_off"] < 0.5
            l, ls, le = row["L_on64"], row["L_us"], row["L_ue"]
            if not row["truth_losing"]:
                row["attribution"] = "NONE"
            elif l <= 0:
                row["attribution"] = "NONE"
            elif max(ls, le) < 0.5 * l:
                row["attribution"] = "INTERACTION"
            elif ls >= 0.5 * l and le >= 0.5 * l:
                row["attribution"] = "BOTH"
            elif ls >= 0.5 * l:
                row["attribution"] = "SEED"
            else:
                row["attribution"] = "EXT"
        rows.append(row)

    dense_rows = [row for row in rows if row["kind"] == "dense"]
    control_rows = {(row["kind"], row["seed"]): row for row in rows
                    if row["kind"] != "dense"}

    # G2 metric controls on the first sealed dense OFF contig.
    first = dense_rows[0]
    case = cases[("dense", first["seed"])]
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    off = read_fasta(out_dir / "off" / f"{first['case']}.fasta")[0]
    base_lin = score_contigs(panel, [off])
    base_circ = score_contigs(panel, [off + off])
    rotation = off[len(off) // 3:] + off[:len(off) // 3]
    deleted = off[:2000] + off[3000:]
    controls = {
        "case": first["case"],
        "rotate_third": {
            "offset": len(off) // 3,
            "d_lin": score_contigs(panel, [rotation]) - base_lin,
            "d_circ": score_contigs(panel, [rotation + rotation]) - base_circ,
        },
        "delete_2000_3000": {
            "d_lin": score_contigs(panel, [deleted]) - base_lin,
            "d_circ": score_contigs(panel, [deleted + deleted]) - base_circ,
        },
    }

    # Binding decision exactly as predeclared.
    g1 = (arms_ok and unique_records and identity["binary_hashes_match"]
          and all(identity["trace_equals_on64"].values())
          and all(identity["noumi_off_equals_on64"].values()))
    g2 = (abs(controls["rotate_third"]["d_circ"]) <= 1e-6
          and controls["delete_2000_3000"]["d_circ"] <= -900)
    truth_losing = [row for row in dense_rows if row["truth_losing"]]
    g3 = len(truth_losing) >= 8
    eligible = [row for row in truth_losing
                if not row["cap_bound"] and not row["degenerate"]]
    counts = {name: sum(row["attribution"] == name for row in eligible)
              for name in ("SEED", "EXT", "BOTH", "INTERACTION")}
    n = len(eligible)
    single = counts["SEED"] + counts["EXT"] + counts["BOTH"]
    g4a = n > 0 and single >= 0.75 * n
    g4b = n > 0 and max(counts["SEED"], counts["EXT"]) >= 0.75 * n
    g4 = g4a and g4b
    clonal = [control_rows[("clonal", seed)] for seed in CLONAL]
    independent = [control_rows[("independent", seed)]
                   for seed in INDEPENDENT]
    clonal_mean = mean(row["d_arm_on64"] for row in clonal)
    independent_mean = mean(row["d_arm_on64"] for row in independent)
    g5 = clonal_mean <= -100 and independent_mean >= 50
    go = g1 and g2 and g3 and g5 and g4
    if not g1:
        verdict = "NO-GO-G1-INTEGRITY"
    elif not g2:
        verdict = "INCONCLUSIVE-METRIC-CONTROLS"
    elif not g3:
        verdict = "INCONCLUSIVE-M-UNREPRODUCED"
    elif not g5:
        verdict = "NO-GO-G5-CONTROLS"
    elif counts["INTERACTION"] >= 0.25 * max(1, n):
        verdict = "NO-GO-M-INTERACTION"
    elif go:
        verdict = "GO-M-SEED" if counts["SEED"] >= counts["EXT"] else "GO-M-EXT"
    else:
        verdict = "NO-GO-M-MIXED"

    summary = {
        "schema": "ivanka.x0Ksvf-gate-attribution-v5.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "base_commit": "729ba110606f14a1deb9228e1e04b2c823fa78a9",
        "origin_main": "63d3982f548673481e0c0af141ea4f5276d7c151",
        "seeds": {"dense": list(DENSE), "independent": list(INDEPENDENT),
                  "clonal": list(CLONAL), "noumi": list(NOUMI)},
        "binaries": {arm: {"path": str(path),
                           "sha256": binary_digests[arm]}
                     for arm, path in binaries.items()},
        "arms": len(declared), "arms_ok": arms_ok,
        "unique_records": unique_records, "identity": identity,
        "cases": rows, "metric_controls": controls,
        "truth_losing_cases": len(truth_losing),
        "eligible_cases": n, "attribution_counts": counts,
        "clonal_mean_d_on64": clonal_mean,
        "independent_mean_d_on64": independent_mean,
        "gates": {"G1_integrity": g1, "G2_metric_controls": g2,
                  "G3_power": g3, "G4_attribution": g4,
                  "G5_controls": g5},
        "go": go, "verdict": verdict,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    (out_dir / "verdict.json").write_text(
        json.dumps({"verdict": verdict, "gates": summary["gates"],
                    "go": go, "attribution_counts": counts,
                    "truth_losing_cases": len(truth_losing),
                    "eligible_cases": n}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"verdict": verdict, "gates": summary["gates"],
                      "truth_losing": len(truth_losing),
                      "attribution": counts, "eligible": n,
                      "elapsed": summary["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
