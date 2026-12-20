"""Independent verifier for the v16 predeclaration (does not import the runner).

Re-derives V0-V7, GO-A/GO-B and every scored T from the sealed outputs,
case manifests and hidden truth using the unchanged canonical scorer.
"""
import argparse
import hashlib
import json
from pathlib import Path

from .pcr_jackpot_umi_molecule import canonical_kmers, score_output

DENSE_SEEDS = (24900, 24901, 24902, 24903, 24904, 24905)
INDEPENDENT_DENSE_SEED = 24910
INDEPENDENT_WIDE_SEED = 24911
MIXTURE_SEED = 24920
NOUMI_SEED = 24921
DIAGNOSTIC_SEED = 24415
DIAGNOSTIC_R1 = "c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858"
DIAGNOSTIC_R2 = "e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9"
ARMS = ("off", "clamp", "indep", "retain2", "both")
BASELINE = {"retain2": "clamp", "both": "indep"}
ANCHOR_OFF_T = 0.9962585741010185
ANCHOR_CLAMP_T = 0.817397630430264
ANCHOR_CLAMP_SHA = "33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664"
RECOVERY, BASELINE_FLOOR, FIX_MARGIN = 0.9, 0.5, 0.05
REGRESSION_MARGIN, CONTROL_MARGIN, SUPPORT_FLOOR = 0.005, 0.01, 0.5
TOL = 1e-5
CONTROLS = (("indep-dense", INDEPENDENT_DENSE_SEED),
            ("indep-wide", INDEPENDENT_WIDE_SEED))


def umi_name(pool, molecules, seed):
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed}"


def case_name(kind, seed):
    if kind == "dense":
        return umi_name("jackpot", 520, seed)
    if kind == "diagnostic":
        return umi_name("jackpot", 520, seed)
    if kind == "indep-dense":
        return umi_name("independent", 520, seed)
    if kind == "indep-wide":
        return umi_name("independent", 2000, seed)
    if kind == "mixture":
        return umi_name("mixture", 520, seed)
    if kind == "noumi":
        return f"pcr_jackpot-s{seed:03d}"
    raise ValueError(kind)


def declared():
    labels = [(f"{arm}-s{DIAGNOSTIC_SEED}", arm, "diagnostic", DIAGNOSTIC_SEED)
              for arm in ARMS]
    for seed in DENSE_SEEDS:
        labels += [(f"{arm}-s{seed}", arm, "dense", seed) for arm in ARMS]
    labels += [(f"{arm}-r-s{DENSE_SEEDS[0]}", arm, "dense", DENSE_SEEDS[0])
               for arm in ("retain2", "both")]
    for kind, seed in (("indep-dense", INDEPENDENT_DENSE_SEED),
                       ("indep-wide", INDEPENDENT_WIDE_SEED),
                       ("mixture", MIXTURE_SEED), ("noumi", NOUMI_SEED)):
        labels += [(f"{arm}-{kind}", arm, kind, seed) for arm in ARMS]
    return labels


def read_fasta(path):
    contigs, name, chunks = [], None, []
    for line in Path(path).read_text().splitlines():
        if line.startswith(">"):
            if name is not None:
                contigs.append((name, "".join(chunks)))
            name, chunks = line[1:], []
        else:
            chunks.append(line.strip())
    if name is not None:
        contigs.append((name, "".join(chunks)))
    return contigs


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def contig_shas(path):
    return [hashlib.sha256(seq.encode()).hexdigest()
            for _, seq in read_fasta(path)]


def truth_kmers(case):
    truth = "".join(seq for _, seq in read_fasta(case / "hidden-truth" / "haplotypes.fasta"))
    return canonical_kmers(truth)


def support(seq, kmers):
    words = canonical_kmers(seq)
    return sum(word in kmers for word in words) / len(words) if words else 0.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data, out = args.data_root, args.out
    summary = json.loads((out / "summary.json").read_text())
    runs = [json.loads(line) for line in (out / "runs.jsonl").read_text().splitlines()]
    seal = dict(line.split("  ", 1)[::-1]
                for line in (out / "SEAL.sha256").read_text().splitlines())
    records = {row["label"]: row["record"] for row in runs}
    names = {row["label"]: row["case"] for row in runs}
    declared_rows = declared()
    problems = []

    def check(condition, message):
        if not condition:
            problems.append(message)
        return condition

    def path(label):
        return out / label / f"{names[label]}.fasta"

    # V0: declared labels exactly once, rc 0, seal over every output.
    check(len(runs) == len(declared_rows) == 57, "V0 record count")
    check(sorted(records) == sorted(label for label, _, _, _ in declared_rows),
          "V0 declared labels")
    check(len(set(records)) == len(runs), "V0 duplicate labels")
    check(all(row["record"]["rc"] == 0 for row in runs), "V0 nonzero rc")
    for label in records:
        check(seal.get(f"{label}/{names[label]}.fasta") == file_sha(path(label)),
              f"V0 seal {label}")
    check(len(seal) == 57, "V0 seal entries")

    scores = {}
    for label, arm, kind, seed in declared_rows:
        case = data / case_name(kind, seed)
        scores[label] = score_output(case, path(label))

    def T(label):
        return scores[label]["truth31_union_recovery"]

    # V2 determinism.
    for arm in ("retain2", "both"):
        check(records[f"{arm}-r-s{DENSE_SEEDS[0]}"]["sha256"]
              == records[f"{arm}-s{DENSE_SEEDS[0]}"]["sha256"], f"V2 {arm}")

    # V3 no-UMI mutual identity.
    noumi = {records[f"{arm}-noumi"]["sha256"] for arm in ARMS}
    check(len(noumi) == 1 and None not in noumi, "V3 no-UMI identity")

    # V4 informative baselines.
    check(all(T(f"off-s{seed}") >= BASELINE_FLOOR for seed in DENSE_SEEDS),
          "V4 dense off")
    check(T("off-mixture") >= BASELINE_FLOOR, "V4 mixture off")
    check(all(T(f"clamp-{name}") >= BASELINE_FLOOR for name, _ in CONTROLS),
          "V4 control clamp")

    # V5 diagnostic reads.
    manifest = json.loads((data / case_name("diagnostic", DIAGNOSTIC_SEED)
                           / "manifest.json").read_text())
    check(manifest["sha256"]["reads/R1.fastq.gz"] == DIAGNOSTIC_R1, "V5 R1")
    check(manifest["sha256"]["reads/R2.fastq.gz"] == DIAGNOSTIC_R2, "V5 R2")

    # V6 prefix-extension wiring.
    for label, arm, kind, seed in declared_rows:
        if arm not in BASELINE or "-r-s" in label:
            continue
        base = f"{BASELINE[arm]}-" + label.split("-", 1)[1]
        fixed_shas, base_shas = contig_shas(path(label)), contig_shas(path(base))
        check(fixed_shas[:len(base_shas)] == base_shas, f"V6 prefix {label}")
    for fixed, baseline in (("retain2", "clamp"), ("both", "indep")):
        check(len(contig_shas(path(f"{baseline}-s{DIAGNOSTIC_SEED}"))) == 1,
              f"V6 24415 {baseline} count")
        check(contig_shas(path(f"{fixed}-s{DIAGNOSTIC_SEED}"))[0]
              == contig_shas(path(f"{baseline}-s{DIAGNOSTIC_SEED}"))[0],
              f"V6 24415 {fixed} first")

    # V7 self-contained context reproduction.
    v7 = {
        "off_ok": abs(T(f"off-s{DIAGNOSTIC_SEED}") - ANCHOR_OFF_T) <= TOL,
        "clamp_ok": abs(T(f"clamp-s{DIAGNOSTIC_SEED}") - ANCHOR_CLAMP_T) <= TOL,
        "clamp_sha_ok": file_sha(path(f"clamp-s{DIAGNOSTIC_SEED}")) == ANCHOR_CLAMP_SHA,
    }
    for key, ok in v7.items():
        check(ok, f"V7 {key}")

    # G conditions.
    def dense_clean(fixed, base):
        return all(T(f"{fixed}-s{s}") >= T(f"{base}-s{s}") - REGRESSION_MARGIN
                   and (T(f"{base}-s{s}") < RECOVERY or T(f"{fixed}-s{s}") >= RECOVERY)
                   for s in DENSE_SEEDS)

    def control_clean(fixed, base):
        return all(T(f"{fixed}-{name}") >= RECOVERY
                   and T(f"{fixed}-{name}") >= T(f"{base}-{name}") - CONTROL_MARGIN
                   for name, _ in CONTROLS)

    def diagnostic_ok(fixed, base):
        return (T(f"{fixed}-s{DIAGNOSTIC_SEED}") >= RECOVERY
                and T(f"{fixed}-s{DIAGNOSTIC_SEED}")
                >= T(f"{base}-s{DIAGNOSTIC_SEED}") + FIX_MARGIN)

    burden = {}
    for fixed, base in BASELINE.items():
        extra_ok, support_ok = True, True
        for label, arm, kind, seed in declared_rows:
            if arm != fixed or "-r-s" in label:
                continue
            base_label = f"{base}-" + label.split("-", 1)[1]
            fixed_shas, base_shas = contig_shas(path(label)), contig_shas(path(base_label))
            if len(fixed_shas) > len(base_shas) + 1:
                extra_ok = False
            if len(fixed_shas) > len(base_shas):
                kmers = truth_kmers(data / case_name(kind, seed))
                for _, seq in read_fasta(path(label))[len(base_shas):]:
                    if support(seq, kmers) < SUPPORT_FLOOR:
                        support_ok = False
        burden[fixed] = {"extra_ok": extra_ok, "support_ok": support_ok}

    conditions = {
        "A1": diagnostic_ok("retain2", "clamp"),
        "A2": dense_clean("retain2", "clamp"),
        "A3": control_clean("retain2", "clamp"),
        "A4": T("retain2-mixture") >= T("off-mixture") - REGRESSION_MARGIN,
        "A5": burden["retain2"]["extra_ok"] and burden["retain2"]["support_ok"],
        "B1": diagnostic_ok("both", "indep"),
        "B2": dense_clean("both", "indep"),
        "B3": control_clean("both", "indep"),
        "B4": T("both-mixture") >= T("off-mixture") - REGRESSION_MARGIN,
        "B5": burden["both"]["extra_ok"] and burden["both"]["support_ok"],
    }
    for name, ok in conditions.items():
        check(ok, f"G {name}")
    go_a = all(conditions[key] for key in ("A1", "A2", "A3", "A4", "A5"))
    go_b = all(conditions[key] for key in ("B1", "B2", "B3", "B4", "B5"))
    validity_ok = not any(problem.startswith("V") for problem in problems)
    expected = ("INVALID" if not validity_ok else "GO" if go_a and go_b else "NO-GO")
    check(sorted(summary["means"]) == sorted(ARMS), "summary means arms")
    for arm in ARMS:
        check(abs(summary["means"][arm]
                  - sum(T(f"{arm}-s{s}") for s in DENSE_SEEDS) / len(DENSE_SEEDS)) < 1e-12,
              f"summary mean {arm}")
    for seed in DENSE_SEEDS:
        for arm in ARMS:
            check(abs(summary["per_seed"][str(seed)][arm]["truth31_union_recovery"]
                      - T(f"{arm}-s{seed}")) < 1e-12, f"summary dense {arm} {seed}")
    for name, _ in CONTROLS:
        for arm in ARMS:
            check(abs(summary["controls"][name][arm]["truth31_union_recovery"]
                      - T(f"{arm}-{name}")) < 1e-12, f"summary control {arm} {name}")
    for arm in ARMS:
        check(abs(summary["mixture"][arm]["truth31_union_recovery"]
                  - T(f"{arm}-mixture")) < 1e-12, f"summary mixture {arm}")
        check(abs(summary["diagnostic"][arm]["truth31_union_recovery"]
                  - T(f"{arm}-s{DIAGNOSTIC_SEED}")) < 1e-12, f"summary diagnostic {arm}")
    check(summary["decision"] == expected, f"summary decision {summary['decision']} vs {expected}")
    check(summary["conditions"]["go_a"] == go_a, "summary go_a")
    check(summary["conditions"]["go_b"] == go_b, "summary go_b")
    check(summary["v7"]["ok"] == all(v7.values()), "summary v7")

    print(json.dumps({
        "problems": problems,
        "v7": v7,
        "conditions": conditions,
        "go_a": go_a,
        "go_b": go_b,
        "decision": expected,
        "verifier": "PASS" if not problems else "FAIL",
    }, indent=2, sort_keys=True))
    raise SystemExit(0 if not problems else 1)


if __name__ == "__main__":
    main()
