"""Independent verifier for the v19 assigned-denominator repair experiment.

Does not import the runner. Re-reads the sealed bytes, re-scores every FASTA
with the unchanged canonical scorer, re-derives V0-V7 and the binding
decision, and reports problems instead of trusting summary.json.
"""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_molecule import canonical_kmers, score_output
from .synthetic import fingerprint

DENSE_SEEDS = tuple(range(25200, 25212))
DIAGNOSTIC_SEEDS = (25131, 25146, 25112)
DIAGNOSTIC_CLAMP_T = {25131: 0.67912, 25146: 0.86785, 25112: 0.99646}
ARMS = ("off", "on64", "clamp", "retain2")
RECOVERY, FIX_MARGIN, REGRESSION_MARGIN = 0.9, 0.05, 0.005
TRUTH_SUPPORT_FLOOR, ANCHOR_TOLERANCE = 0.5, 1e-4
PINNED = {
    "off": "565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7",
    "on64": "27d0c488a975a579c9f7ab518aff0166c37be2831e94405a51076ec6c71d67b7",
    "clamp": "1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32",
    "retain2": "678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57",
}


def labels():
    result = [f"{arm}-s{seed}" for seed in DENSE_SEEDS for arm in ARMS]
    result.append(f"retain2-r-s{DENSE_SEEDS[0]}")
    result += [f"{arm}-noumi" for arm in ARMS]
    result += [f"retain2-d-s{seed}" for seed in DIAGNOSTIC_SEEDS]
    return result


def read_fasta(path):
    contigs, name, chunks = [], None, []
    for line in Path(path).read_text().splitlines():
        if line.startswith(">"):
            if name is not None:
                contigs.append("".join(chunks))
            name, chunks = line[1:], []
        else:
            chunks.append(line.strip())
    if name is not None:
        contigs.append("".join(chunks))
    return contigs


def contig_digests(path):
    return [hashlib.sha256(seq.encode()).hexdigest()
            for seq in read_fasta(path)]


def truth_kmers(case):
    truth = "".join(read_fasta(case / "hidden-truth" / "haplotypes.fasta"))
    return canonical_kmers(truth)


def truth_support(sequence, kmers):
    words = canonical_kmers(sequence)
    return (sum(word in kmers for word in words) / len(words)) if words else 0.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--v18-evidence", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    out, v18 = args.out, args.v18_evidence
    problems = []
    summary = json.loads((out / "summary.json").read_text())

    rows = [json.loads(line) for line in
            (out / "runs.jsonl").read_text().splitlines()]
    records = {row["label"]: row for row in rows}
    if len(rows) != len(records):
        problems.append("duplicate run records")
    if sorted(records) != sorted(labels()):
        problems.append("declared label set mismatch")
    for label, row in records.items():
        record = row["record"]
        output = out / label / f"{row['case']}.fasta"
        if record["rc"] != 0:
            problems.append(f"{label}: rc {record['rc']}")
        if not output.is_file() or fingerprint(output) != record["sha256"]:
            problems.append(f"{label}: output digest mismatch")

    seal = {}
    for line in (out / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        seal[relative] = digest
    for relative, digest in seal.items():
        if fingerprint(out / relative) != digest:
            problems.append(f"seal mismatch: {relative}")
    if len(seal) != len(records):
        problems.append("seal entry count differs from records")

    for arm, digest in PINNED.items():
        if fingerprint(args.bin_dir / f"ivanka-{arm}") != digest:
            problems.append(f"binary identity: {arm}")

    sealed = json.loads((v18 / "out" / "case-manifests.json").read_text())
    cases, manifests = {}, {}
    for seed in DENSE_SEEDS:
        case = args.data_root / f"pcr_jackpot-jackpot-m520-s{seed}"
        cases[("dense", seed)] = case
        manifests[seed] = json.loads((case / "manifest.json").read_text())
        for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                         "hidden-truth/haplotypes.fasta"):
            if (fingerprint(case / relative)
                    != manifests[seed]["sha256"][relative]):
                problems.append(f"dense {seed}: case digest {relative}")
    noumi = args.data_root / "pcr_jackpot-s25212"
    cases[("noumi", 25212)] = noumi
    for seed in DIAGNOSTIC_SEEDS:
        case = args.data_root / f"pcr_jackpot-jackpot-m520-s{seed}"
        cases[("diagnostic", seed)] = case
        sealed_case = sealed[f"dense-{seed}"]
        manifest = json.loads((case / "manifest.json").read_text())
        for relative, digest in sealed_case["sha256"].items():
            if fingerprint(case / relative) != digest:
                problems.append(f"diagnostic {seed}: sealed digest {relative}")

    def output(label):
        return out / label / f"{records[label]['case']}.fasta"

    def t_score(label, case):
        return score_output(case, output(label))["truth31_union_recovery"]

    per_seed = {seed: {arm: t_score(f"{arm}-s{seed}", cases[("dense", seed)])
                       for arm in ARMS} for seed in DENSE_SEEDS}
    clamp = {}
    for seed in DIAGNOSTIC_SEEDS:
        case = cases[("diagnostic", seed)]
        path = v18 / "out" / f"clamp-s{seed}" / f"{case.name}.fasta"
        wanted = f"clamp-s{seed}/{case.name}.fasta"
        if seal_digest := next((line.split("  ", 1)[0]
                               for line in (v18 / "out" / "SEAL.sha256")
                               .read_text().splitlines()
                               if line.split("  ", 1)[1] == wanted), None):
            if fingerprint(path) != seal_digest:
                problems.append(f"diagnostic {seed}: v18 clamp seal")
        else:
            problems.append(f"diagnostic {seed}: missing v18 clamp seal")
        clamp[seed] = score_output(case, path)["truth31_union_recovery"]
        if abs(clamp[seed] - DIAGNOSTIC_CLAMP_T[seed]) > ANCHOR_TOLERANCE:
            problems.append(f"diagnostic {seed}: clamp re-score")
    retain2_diag = {seed: t_score(f"retain2-d-s{seed}",
                                 cases[("diagnostic", seed)])
                    for seed in DIAGNOSTIC_SEEDS}

    burden_extra, burden_supported = True, True
    for seed in DENSE_SEEDS:
        base = contig_digests(output(f"clamp-s{seed}"))
        fixed = contig_digests(output(f"retain2-s{seed}"))
        if fixed[:len(base)] != base:
            problems.append(f"dense {seed}: retain2 not prefix-extension")
        if len(fixed) > len(base) + 1:
            burden_extra = False
        if len(fixed) > len(base):
            kmers = truth_kmers(cases[("dense", seed)])
            for seq in read_fasta(output(f"retain2-s{seed}"))[len(base):]:
                if truth_support(seq, kmers) < TRUTH_SUPPORT_FLOOR:
                    burden_supported = False
    for seed in DIAGNOSTIC_SEEDS:
        case = cases[("diagnostic", seed)]
        base = contig_digests(v18 / "out" / f"clamp-s{seed}" / f"{case.name}.fasta")
        fixed = contig_digests(output(f"retain2-d-s{seed}"))
        if fixed[:len(base)] != base:
            problems.append(f"diagnostic {seed}: retain2 not prefix-extension")
        if len(fixed) > len(base) + 1:
            burden_extra = False
        if len(fixed) > len(base):
            kmers = truth_kmers(case)
            for seq in read_fasta(output(f"retain2-d-s{seed}"))[len(base):]:
                if truth_support(seq, kmers) < TRUTH_SUPPORT_FLOOR:
                    burden_supported = False

    repeat = (records[f"retain2-s{DENSE_SEEDS[0]}"]["record"]["sha256"]
              == records[f"retain2-r-s{DENSE_SEEDS[0]}"]["record"]["sha256"])
    if not repeat:
        problems.append("determinism")
    noumi_digests = {records[f"{arm}-noumi"]["record"]["sha256"]
                     for arm in ARMS}
    if len(noumi_digests) != 1:
        problems.append("no-UMI identity")
    if any(per_seed[seed]["off"] < 0.5 for seed in DENSE_SEEDS):
        problems.append("informative baseline")
    if not (burden_extra and burden_supported):
        problems.append("burden")

    r1 = retain2_diag[25131] >= RECOVERY and retain2_diag[25131] >= clamp[25131] + FIX_MARGIN
    r2 = retain2_diag[25146] >= RECOVERY and retain2_diag[25146] >= clamp[25146] + FIX_MARGIN
    safety = all(per_seed[seed]["retain2"] >= per_seed[seed]["clamp"] - REGRESSION_MARGIN
                 and (per_seed[seed]["clamp"] < RECOVERY
                      or per_seed[seed]["retain2"] >= RECOVERY)
                 for seed in DENSE_SEEDS)
    if problems:
        verdict = "INVALID"
    elif not (safety and burden_extra and burden_supported):
        verdict = "REGRESSION-FAILS"
    elif r1 and r2:
        verdict = "REPAIR-GO"
    elif r1 or r2:
        verdict = "REPAIR-PARTIAL"
    else:
        verdict = "REPAIR-NOT-SUPPORTED"
    report = {
        "schema": "ivanka.assigned-repair-v19.verify.v1",
        "problems": problems,
        "problems_count": len(problems),
        "verdict": verdict,
        "summary_decision": summary["decision"],
        "decision_agrees": verdict == summary["decision"],
        "diagnostic_T": {"clamp": {str(s): clamp[s] for s in clamp},
                         "retain2": {str(s): retain2_diag[s] for s in retain2_diag}},
        "conditions": {"R1-repair-25131": r1, "R2-repair-25146": r2,
                       "S-fresh-safety": safety,
                       "B-burden": burden_extra and burden_supported},
        "means": {arm: mean(per_seed[seed][arm] for seed in DENSE_SEEDS)
                  for arm in ARMS},
    }
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if not problems and report["decision_agrees"] else 1)


if __name__ == "__main__":
    main()
