"""Independent verifier for the v20 canonical-wiring experiment.

Does not import the runner. Re-reads the sealed bytes, re-scores every FASTA
with the unchanged canonical scorer, re-derives V0-V7 (including the
orientation-canonical wiring gate), the separately predeclared H0/burden
conditions and the binding verdict, and reports problems instead of
trusting summary.json.
"""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_molecule import canonical_kmers, score_output
from .synthetic import fingerprint

DENSE_SEEDS = tuple(range(25300, 25312))
NOUMI_SEED = 25312
NEW_DIAGNOSTIC_SEEDS = (25125, 25139, 25145)
NEW_DIAGNOSTIC_CLAMP_T = {25125: 0.99627, 25139: 0.98373, 25145: 0.99106}
SEALED_SEEDS = (25131, 25146, 25112)
SEALED_CLAMP_T = {25131: 0.67912, 25146: 0.86785, 25112: 0.99646}
SEALED_RETAIN2_T = {25131: 0.98184, 25146: 0.86785, 25112: 0.99646}
ARMS = ("off", "on64", "clamp", "retain2")
BASELINE, FIXED = "clamp", "retain2"
RECOVERY, FIX_MARGIN, REGRESSION_MARGIN = 0.9, 0.05, 0.005
TRUTH_SUPPORT_FLOOR, ANCHOR_TOLERANCE = 0.5, 1e-4
H0_TOLERANCE = 1e-9
BURDEN_MAX_SEEDS, BURDEN_MEAN_MARGIN = 2, -0.001
PINNED = {
    "off": "565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7",
    "on64": "27d0c488a975a579c9f7ab518aff0166c37be2831e94405a51076ec6c71d67b7",
    "clamp": "1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32",
    "retain2": "678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57",
}
V18_SEAL_SHA256 = "36a697c46aba347788df8cc7c8b5bf53bf3ffd98cd26aff4f28e8635ada53d92"
V19_SEAL_SHA256 = "e47b415f0a8b4792275562e033b4cb3b2760af61ebc7301e924df08668a41164"
V19_BUNDLE_SHA256 = "8f20fe824826dc22bbdd32adb45722ca1996cebec15c55c716b8d112208a8328"


def labels():
    result = [f"{arm}-s{seed}" for seed in DENSE_SEEDS for arm in ARMS]
    result.append(f"retain2-r-s{DENSE_SEEDS[0]}")
    result += [f"{arm}-noumi" for arm in ARMS]
    result += [f"retain2-d-s{seed}" for seed in NEW_DIAGNOSTIC_SEEDS]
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


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canonical(sequence):
    return min(sequence, reverse_complement(sequence))


def prefix_extension(base, fixed):
    return (fixed.startswith(base)
            or reverse_complement(fixed).startswith(base))


def wiring_problems(tag, base_path, fixed_path):
    base, fixed = read_fasta(base_path), read_fasta(fixed_path)
    problems = []
    for index, sequence in enumerate(base):
        if index >= len(fixed):
            problems.append(f"{tag}: missing fixed contig {index}")
        elif not prefix_extension(sequence, fixed[index]):
            problems.append(f"{tag}: contig {index} not orientation-canonical "
                            "prefix-extension")
    return problems


def truth_kmers(case):
    truth = "".join(read_fasta(case / "hidden-truth" / "haplotypes.fasta"))
    return canonical_kmers(truth)


def truth_support(sequence, kmers):
    words = canonical_kmers(sequence)
    return (sum(word in kmers for word in words) / len(words)) if words else 0.0


def seal_entries(root):
    entries = {}
    for line in (Path(root) / "out" / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        entries[relative] = digest
    return entries


def bundle_digest(root, relative):
    for line in (Path(root) / "SHA256SUMS").read_text().splitlines():
        digest, candidate = line.split("  ", 1)
        if candidate == f"./out/{relative}":
            return digest
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--v18-evidence", type=Path, required=True)
    parser.add_argument("--v19-evidence", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    out, v18, v19 = args.out, args.v18_evidence, args.v19_evidence
    problems = []
    summary = json.loads((out / "summary.json").read_text())

    rows = [json.loads(line) for line in
            (out / "runs.jsonl").read_text().splitlines()]
    records = {row["label"]: row for row in rows}
    if len(rows) != len(records):
        problems.append("duplicate run records")
    if sorted(records) != sorted(labels()):
        problems.append("declared label set mismatch")
    expected_case = {}
    for seed in DENSE_SEEDS:
        for arm in ARMS:
            expected_case[f"{arm}-s{seed}"] = f"pcr_jackpot-jackpot-m520-s{seed}"
    expected_case[f"retain2-r-s{DENSE_SEEDS[0]}"] = (
        f"pcr_jackpot-jackpot-m520-s{DENSE_SEEDS[0]}")
    for arm in ARMS:
        expected_case[f"{arm}-noumi"] = f"pcr_jackpot-s{NOUMI_SEED}"
    for seed in NEW_DIAGNOSTIC_SEEDS:
        expected_case[f"retain2-d-s{seed}"] = f"pcr_jackpot-jackpot-m520-s{seed}"
    for label, row in records.items():
        record = row["record"]
        if row["case"] != expected_case.get(label):
            problems.append(f"{label}: case name {row['case']} is not declared")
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

    if fingerprint(v18 / "out" / "SEAL.sha256") != V18_SEAL_SHA256:
        problems.append("v18 seal identity")
    if fingerprint(v19 / "out" / "SEAL.sha256") != V19_SEAL_SHA256:
        problems.append("v19 seal identity")
    if fingerprint(v19 / "SHA256SUMS") != V19_BUNDLE_SHA256:
        problems.append("v19 bundle identity")
    v18_seal, v19_seal = seal_entries(v18), seal_entries(v19)

    sealed = json.loads((v18 / "out" / "case-manifests.json").read_text())
    cases = {}
    for seed in DENSE_SEEDS:
        case = args.data_root / f"pcr_jackpot-jackpot-m520-s{seed}"
        cases[("dense", seed)] = case
        manifest = json.loads((case / "manifest.json").read_text())
        for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                         "hidden-truth/haplotypes.fasta"):
            if (fingerprint(case / relative)
                    != manifest["sha256"][relative]):
                problems.append(f"dense {seed}: case digest {relative}")
    cases[("noumi", NOUMI_SEED)] = args.data_root / f"pcr_jackpot-s{NOUMI_SEED}"
    for seed in NEW_DIAGNOSTIC_SEEDS + SEALED_SEEDS:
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

    def t_path(case, path):
        return score_output(case, path)["truth31_union_recovery"]

    per_seed = {seed: {arm: t_score(f"{arm}-s{seed}", cases[("dense", seed)])
                       for arm in ARMS} for seed in DENSE_SEEDS}

    new_clamp = {}
    for seed in NEW_DIAGNOSTIC_SEEDS:
        case = cases[("diagnostic", seed)]
        relative = f"clamp-s{seed}/{case.name}.fasta"
        path = v18 / "out" / relative
        if not path.is_file() or fingerprint(path) != v18_seal.get(relative):
            problems.append(f"diagnostic {seed}: v18 clamp seal")
        new_clamp[seed] = t_path(case, path)
        if abs(new_clamp[seed] - NEW_DIAGNOSTIC_CLAMP_T[seed]) > ANCHOR_TOLERANCE:
            problems.append(f"diagnostic {seed}: clamp re-score")
    new_retain2 = {seed: t_score(f"retain2-d-s{seed}",
                                cases[("diagnostic", seed)])
                   for seed in NEW_DIAGNOSTIC_SEEDS}

    sealed_clamp, sealed_retain2, sealed_paths = {}, {}, {}
    for seed in SEALED_SEEDS:
        case = cases[("diagnostic", seed)]
        clamp_relative = f"clamp-s{seed}/{case.name}.fasta"
        fixed_relative = f"retain2-d-s{seed}/{case.name}.fasta"
        clamp_path = v18 / "out" / clamp_relative
        fixed_path = v19 / "out" / fixed_relative
        if (not clamp_path.is_file()
                or fingerprint(clamp_path) != v18_seal.get(clamp_relative)):
            problems.append(f"sealed {seed}: v18 clamp seal")
        if (not fixed_path.is_file()
                or fingerprint(fixed_path) != v19_seal.get(fixed_relative)):
            problems.append(f"sealed {seed}: v19 retain2 seal")
        if bundle_digest(v19, fixed_relative) != v19_seal.get(fixed_relative):
            problems.append(f"sealed {seed}: v19 bundle/seal disagree")
        sealed_clamp[seed] = t_path(case, clamp_path)
        sealed_retain2[seed] = t_path(case, fixed_path)
        sealed_paths[seed] = (clamp_path, fixed_path)
        if abs(sealed_clamp[seed] - SEALED_CLAMP_T[seed]) > ANCHOR_TOLERANCE:
            problems.append(f"sealed {seed}: clamp re-score")
        if abs(sealed_retain2[seed] - SEALED_RETAIN2_T[seed]) > ANCHOR_TOLERANCE:
            problems.append(f"sealed {seed}: retain2 re-score")

    burden_extra, burden_supported = True, True
    for seed in DENSE_SEEDS:
        base, fixed = read_fasta(output(f"clamp-s{seed}")), read_fasta(output(f"retain2-s{seed}"))
        problems += wiring_problems(f"dense {seed}", output(f"clamp-s{seed}"),
                                    output(f"retain2-s{seed}"))
        if len(fixed) > len(base) + 1:
            burden_extra = False
        if len(fixed) > len(base):
            kmers = truth_kmers(cases[("dense", seed)])
            for sequence in fixed[len(base):]:
                if truth_support(sequence, kmers) < TRUTH_SUPPORT_FLOOR:
                    burden_supported = False
    for seed in NEW_DIAGNOSTIC_SEEDS:
        case = cases[("diagnostic", seed)]
        base_path = v18 / "out" / f"clamp-s{seed}" / f"{case.name}.fasta"
        fixed_path = output(f"retain2-d-s{seed}")
        base, fixed = read_fasta(base_path), read_fasta(fixed_path)
        problems += wiring_problems(f"diagnostic {seed}", base_path, fixed_path)
        if len(fixed) > len(base) + 1:
            burden_extra = False
        if len(fixed) > len(base):
            kmers = truth_kmers(case)
            for sequence in fixed[len(base):]:
                if truth_support(sequence, kmers) < TRUTH_SUPPORT_FLOOR:
                    burden_supported = False
    for seed in SEALED_SEEDS:
        case = cases[("diagnostic", seed)]
        base_path, fixed_path = sealed_paths[seed]
        base, fixed = read_fasta(base_path), read_fasta(fixed_path)
        problems += wiring_problems(f"sealed {seed}", base_path, fixed_path)
        if len(fixed) > len(base) + 1:
            burden_extra = False
        if len(fixed) > len(base):
            kmers = truth_kmers(case)
            for sequence in fixed[len(base):]:
                if truth_support(sequence, kmers) < TRUTH_SUPPORT_FLOOR:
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

    safety = all(per_seed[seed]["retain2"] >= per_seed[seed]["clamp"] - REGRESSION_MARGIN
                 and (per_seed[seed]["clamp"] < RECOVERY
                      or per_seed[seed]["retain2"] >= RECOVERY)
                 for seed in DENSE_SEEDS)
    extra_seeds = sum(len(read_fasta(output(f"retain2-s{seed}"))) >
                      len(read_fasta(output(f"clamp-s{seed}")))
                      for seed in DENSE_SEEDS)
    mean_delta = mean(per_seed[seed]["retain2"] - per_seed[seed]["clamp"]
                      for seed in DENSE_SEEDS)
    burden_ok = (burden_extra and burden_supported
                 and extra_seeds <= BURDEN_MAX_SEEDS
                 and mean_delta >= BURDEN_MEAN_MARGIN)
    diagnostics_ok = all(
        new_retain2[seed] >= new_clamp[seed] - REGRESSION_MARGIN
        and (new_clamp[seed] < RECOVERY or new_retain2[seed] >= RECOVERY)
        for seed in NEW_DIAGNOSTIC_SEEDS)
    h0 = True
    for seed in SEALED_SEEDS:
        if seed != 25146:
            continue
        clamp_path, fixed_path = sealed_paths[seed]
        clamp, fixed = read_fasta(clamp_path), read_fasta(fixed_path)
        h0 = (len(clamp) == len(fixed)
              and all(canonical(a) == canonical(b)
                      for a, b in zip(clamp, fixed))
              and abs(sealed_clamp[seed] - sealed_retain2[seed]) <= H0_TOLERANCE)
    if problems:
        verdict = "INVALID"
    elif not (safety and burden_ok and diagnostics_ok):
        verdict = "REGRESSION-FAILS"
    elif h0:
        verdict = "H0-CONFIRMED-46"
    else:
        verdict = "H0-REJECTED-46"
    report = {
        "schema": "ivanka.canonical-wiring-v20.verify.v1",
        "problems": problems,
        "problems_count": len(problems),
        "verdict": verdict,
        "summary_decision": summary["decision"],
        "decision_agrees": verdict == summary["decision"],
        "conditions": {"S-fresh-safety": safety,
                       "B-fresh-burden-acceptable": burden_ok,
                       "D-new-diagnostics-preserved": diagnostics_ok,
                       "H0-46-acceptable": h0},
        "fresh_extra_seed_count": extra_seeds,
        "fresh_mean_delta": mean_delta,
        "new_diagnostic_T": {"clamp": {str(s): new_clamp[s] for s in new_clamp},
                             "retain2": {str(s): new_retain2[s]
                                         for s in new_retain2}},
        "sealed_T": {"clamp": {str(s): sealed_clamp[s] for s in sealed_clamp},
                     "retain2": {str(s): sealed_retain2[s]
                                 for s in sealed_retain2}},
        "means": {arm: mean(per_seed[seed][arm] for seed in DENSE_SEEDS)
                  for arm in ARMS},
    }
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if not problems and report["decision_agrees"] else 1)



if __name__ == "__main__":
    main()
