#!/usr/bin/env python3
"""Declared seed-18059 dense-jackpot mechanism isolation.

Implements evidence/PREDECLARATION-18059.md
(sha256 0669ec6121c7b4c1f6c27e829fa697ffc1d61bb3be583a8b4876ae3bab8b0347).

Phases are strictly ordered: regenerate and verify the pinned cases, run every
declared arm with reads only, seal every output by sha256, and only then open
truth for scoring. No prior case, output or run record is reused.
"""
import argparse
import hashlib
import json
import re
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path("/workspace/WLrFRYSLzHYhHNvR05X0eA-suffering-x0Ksvf-18059-20261214/arms")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "benchmarks"))

from benchmarks.expanded.score import read_fasta, reference_truths  # noqa: E402
from benchmarks.expanded.synthetic import (  # noqa: E402
    PCR_JACKPOT_UMI_MODE, fingerprint, generate_case)
from benchmarks.raw_multitruth_alignment import score_panel  # noqa: E402

PREDECLARATION_SHA256 = (
    "0669ec6121c7b4c1f6c27e829fa697ffc1d61bb3be583a8b4876ae3bab8b0347")
MOLECULES = 520

# Pinned panel: recorded manifest read/truth digests of the sealed prior cases.
PINNED = {
    18059: {
        "reads/R1.fastq.gz": "29fe15c0503aaa89eeeea4d1fc9e3f201a4510ba3f24d2951b87279a5e7876a0",
        "reads/R2.fastq.gz": "6eafe7b5a6472a18d27b5749c10da7614a2894bfd3fffa491d38f14a8ae9c855",
        "hidden-truth/haplotypes.fasta": "dad339daeac6b9240af9328d566080ab46b5012fbb1a5af6cadb04da2f999bda",
        "hidden-truth/molecule-labels.json": "ac8fd68e9e52b270bb09a1b3278d34c6a1c027675157df4145b9938b0b53fe39",
    },
    1083: {
        "reads/R1.fastq.gz": "b0e3fc36b9f21fb49610c0ba9059b57a15139666a3f30545eca6124f4b236a9c",
        "reads/R2.fastq.gz": "8b4359b5d99506edd71f9bd80155e657c55111142b5a39441bc2b850868e5c1a",
        "hidden-truth/haplotypes.fasta": "bc1ad8bcb4312bf6dcf4173295ad59bff7ef73fef57e9436ff568d203315447d",
    },
    18032: {
        "reads/R1.fastq.gz": "f07016fa358cfa72f5811072417a290d38647e889085d23abe3e9ad54c07a2f8",
        "reads/R2.fastq.gz": "929bfd9282f758076b4dcb6127646f551caa46c5587044ff34693d68d10c6451",
        "hidden-truth/haplotypes.fasta": "af40cf13df8c40411d5890c3258ea7a3aa3e51495fdc22d36ab8dd21e3f5eccf",
    },
}
NOUMI = (24100,)
DENSE_ARMS = ("off", "on64", "us", "ue", "on128", "on16", "trace")
CONTROL_ARMS = ("off", "on64", "us", "ue")
NOUMI_ARMS = ("off", "on64")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def case_name(seed):
    return f"pcr_jackpot-jackpot-m{MOLECULES}-s{seed:03d}"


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


def structure(off, on):
    best = (0, 0)
    for r in range(len(off)):
        k = 0
        while k < min(len(on), len(off) - r) and on[k] == off[r + k]:
            k += 1
        if k > best[1]:
            best = (r, k)
    rotation, matched = best
    tail = on[matched:]
    duplication = 0
    for length in range(len(on) - 20, 19, -1):
        suffix = on[len(on) - length:]
        if suffix in on[:len(on) - length]:
            duplication = length
            break
    return {"rotation": rotation, "rotation_match": matched,
            "tail_length": len(tail),
            "duplication_length": duplication,
            "structure": "REPEAT" if duplication >= 100 else "EXCHANGE",
            "tail_in_off_at": off.find(tail[:60]) if len(tail) >= 60 else None}


def map_to_truth(query, truth, k=31):
    """Descriptive exact-k-mer anchor mapping; returns the modal offset."""
    index = {}
    for i in range(len(truth) - k + 1):
        word = truth[i:i + k]
        if set(word) <= set("ACGT"):
            index.setdefault(word, []).append(i)
    votes = {}
    for j in range(len(query) - k + 1):
        word = query[j:j + k]
        for pos in index.get(word, ()):
            offset = pos - j
            votes[offset] = votes.get(offset, 0) + 1
    if not votes:
        return {"offset": None, "support": 0, "kmers": 0}
    offset, support = max(votes.items(), key=lambda kv: kv[1])
    total = sum(1 for j in range(len(query) - k + 1)
                if query[j:j + k] in index)
    return {"offset": offset, "support": support, "anchored_kmers": total}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    binaries = {arm: args.bin_dir / f"ivanka-{arm}" for arm in DENSE_ARMS}
    binary_digests = {arm: fingerprint(path) for arm, path in binaries.items()}

    # Phase A0: regenerate the pinned dense cases and verify every digest.
    cases = {}
    panel_checks = {}
    for seed in PINNED:
        case = args.data_root / case_name(seed)
        if not (case / "manifest.json").is_file():
            if case.is_dir():
                shutil.rmtree(case)
            generate_case(args.data_root, "pcr_jackpot", seed, 20000,
                          umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
                          umi_molecules=MOLECULES)
        manifest = json.loads((case / "manifest.json").read_text())
        observed = {name: manifest["sha256"][name] for name in PINNED[seed]}
        panel_checks[str(seed)] = {
            "expected": PINNED[seed], "observed": observed,
            "match": observed == PINNED[seed]}
        cases[seed] = case
    for seed in NOUMI:
        case = args.data_root / f"pcr_jackpot-s{seed:03d}"
        if not (case / "manifest.json").is_file():
            if case.is_dir():
                shutil.rmtree(case)
            generate_case(args.data_root, "pcr_jackpot", seed)
        cases[seed] = case
    manifests = {case.name: json.loads((case / "manifest.json").read_text())
                 for case in cases.values()}
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")
    (out_dir / "panel-checks.json").write_text(
        json.dumps(panel_checks, indent=2, sort_keys=True) + "\n")
    if not all(check["match"] for check in panel_checks.values()):
        print("G0 FAIL panel mismatch", json.dumps(panel_checks, indent=2))
        return 1

    # Phase A: declared arms.
    declared = []
    for seed in (18059,):
        declared += [(arm, seed) for arm in DENSE_ARMS]
    for seed in (1083, 18032):
        declared += [(arm, seed) for arm in CONTROL_ARMS]
    for seed in NOUMI:
        declared += [(arm, seed) for arm in NOUMI_ARMS]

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

    def name_of(seed):
        return (case_name(seed) if seed in PINNED
                else f"pcr_jackpot-s{seed:03d}")

    def run(arm, seed):
        name = name_of(seed)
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

    # Phase B: seal before any truth is opened.
    seal = seal_outputs(out_dir, records)
    seal_ok = subprocess.run(["sha256sum", "-c", seal.name], cwd=out_dir,
                             capture_output=True, text=True).returncode == 0
    arms_ok = all(record["rc"] == 0 and record["sha256"]
                  for record in records.values())
    unique_records = len(records) == len(declared)

    def digest(arm, seed):
        return records[(arm, name_of(seed))]["sha256"]

    noumi_identity = all(digest("off", seed) == digest("on64", seed)
                         for seed in NOUMI)

    # Phase C: open truth post hoc and score.
    rows = {}
    panels = {}
    for seed, case in cases.items():
        manifest = json.loads((case / "manifest.json").read_text())
        panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
        if len(panel) != 1:
            raise ValueError("expected one qualifying truth")
        panels[seed] = panel
        arms = (DENSE_ARMS if seed == 18059
                else NOUMI_ARMS if seed in NOUMI else CONTROL_ARMS)
        row = {"seed": seed, "case": name_of(seed),
               "truth_length": len(panel[0][1])}
        contigs = {}
        for arm in arms:
            path = out_dir / arm / f"{name_of(seed)}.fasta"
            contigs[arm] = read_fasta(path) if path.is_file() else []
            row[f"score_{arm}"] = score_contigs(panel, contigs[arm])
            row[f"truth31_{arm}"] = truth31(panel, contigs[arm])
            row[f"d_lin_{arm}"] = row[f"score_{arm}"] - row["score_off"]
            row[f"d_circ_{arm}"] = (
                score_contigs(panel, [c + c for c in contigs[arm]])
                - score_contigs(panel, [c + c for c in contigs["off"]]))
        if seed == 18059:
            row["cap_bound"] = digest("on128", seed) != digest("on64", seed)
            row["cap16_equal_off"] = digest("on16", seed) == digest("off", seed)
        if seed == 18059:
            row["trace"] = parse_trace(out_dir / "logs" / "trace" /
                                       f"{name_of(seed)}.log")
        if contigs.get("off") and contigs.get("on64"):
            row["structure"] = structure(contigs["off"][0], contigs["on64"][0])
        rows[seed] = row

    target = rows[18059]
    zero = rows[1083]
    rep = rows[18032]

    # G3 metric controls on the sealed target OFF contig.
    panel = panels[18059]
    off = read_fasta(out_dir / "off" / f"{case_name(18059)}.fasta")[0]
    base_lin = score_contigs(panel, [off])
    base_circ = score_contigs(panel, [off + off])
    rotation = off[len(off) // 3:] + off[:len(off) // 3]
    deleted = off[:2000] + off[3000:]
    controls = {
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

    # G5 attribution exactly as predeclared.
    def neutral(arm):
        return (abs(target[f"d_circ_{arm}"]) <= 50
                and abs(target[f"truth31_{arm}"] - target["truth31_off"]) <= 0.001)

    def reproduces(arm):
        return (abs(target[f"d_circ_{arm}"] - target["d_circ_on64"]) <= 50
                and abs(target[f"truth31_{arm}"] - target["truth31_on64"]) <= 0.001)

    if reproduces("ue") and neutral("us"):
        attribution = "EXT"
    elif reproduces("us") and neutral("ue"):
        attribution = "SEED"
    elif reproduces("us") and reproduces("ue"):
        attribution = "BOTH"
    elif (not reproduces("us") and not reproduces("ue")
          and not neutral("us") and not neutral("ue")):
        attribution = "INTERACTION"
    else:
        attribution = "UNDETERMINED"

    # Descriptive: is the terminal duplication truth-redundant or truth-real?
    dup_note = {}
    dup = target["structure"]["duplication_length"]
    if dup >= 100 and target.get("structure"):
        on = read_fasta(out_dir / "on64" / f"{case_name(18059)}.fasta")[0]
        truth = panels[18059][0][1]
        first, second = on[:dup], on[-dup:]
        t31_on = truth31(panel, [on])
        t31_dedup = truth31(panel, [on[:-dup]])
        dup_note = {
            "duplication_length": dup,
            "truth31_on": t31_on,
            "truth31_without_duplication": t31_dedup,
            "duplication_truth_redundant": t31_dedup >= t31_on - 0.001,
            "first_copy_to_truth": map_to_truth(first, truth),
            "second_copy_to_truth": map_to_truth(second, truth),
        }

    gates = {
        "G0_panel": all(check["match"] for check in panel_checks.values()),
        "G1_integrity": bool(arms_ok and unique_records and seal_ok
                             and noumi_identity),
        "G2_target_reproduces": bool(abs(target["d_circ_on64"]) >= 100
                                     and abs(target["d_lin_on64"]) >= 50),
        "G3_metric_controls": bool(
            abs(controls["rotate_third"]["d_circ"]) <= 1e-6
            and controls["delete_2000_3000"]["d_circ"] <= -900),
        "G4_zero_control": bool(abs(zero["d_circ_on64"]) <= 50),
        "G5_attribution": attribution != "UNDETERMINED",
    }
    go = all(gates.values())
    verdict = f"GO-M-{attribution}" if go else "NO-GO"
    reasons = [name for name, ok in gates.items() if not ok]

    summary = {
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "source_tip": "360fa1e0fef36cadf5f4c895a8b37429220cbd90",
        "binary_sha256": binary_digests,
        "arms": len(records), "arms_ok": arms_ok,
        "unique_records": unique_records, "seal_ok": seal_ok,
        "seal_file": str(seal),
        "noumi_off_equals_on64": noumi_identity,
        "panel_checks": panel_checks,
        "target": target, "zero_control": zero,
        "representation_control": rep,
        "metric_controls": controls,
        "attribution": attribution,
        "duplication_note": dup_note,
        "gates": gates, "go": go, "verdict": verdict,
        "reasons": reasons,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps({"verdict": verdict, "reasons": reasons,
                      "attribution": attribution,
                      "gates": gates,
                      "target_d_lin": target["d_lin_on64"],
                      "target_d_circ": target["d_circ_on64"],
                      "target_truth31": [target["truth31_off"],
                                         target["truth31_on64"]],
                      "structure": target.get("structure"),
                      "duplication_note": dup_note}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
