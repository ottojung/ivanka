"""Bounded v20 canonical-wiring experiment.

The binding design is PREDECLARATION-canonical-wiring-v20-20261221.md
(sha256 55233391...). Phases are strictly ordered: generate and verify the
declared cases, run the declared arms with reads only, seal every output
digest, and only then open hidden truth for post hoc canonical scoring.

The questions are (1) whether the orientation-canonical wiring gate passes
the exact v19 failure on 25131, (2) whether H0 on 25146 is the accepted
mechanism under a predeclared sealed-bytes equality test, and (3) whether
the assigned-denominator retain2 arm preserves clamp on the three
clamp-restored exact empties and on a fresh dense panel with acceptable
burden.
"""
import argparse
import hashlib
import json
import resource
import shutil
import subprocess
import time
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_cap_boundary import ensure_noumi_case
from .pcr_jackpot_umi_molecule import (canonical_kmers, clear_partial,
                                      score_output, seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

DENSE_SEEDS = tuple(range(25300, 25312))
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
NOUMI_SEED = 25312
NOUMI_PAIRS = 2000
NEW_DIAGNOSTIC_SEEDS = (25125, 25139, 25145)
NEW_DIAGNOSTIC_CLAMP_T = {25125: 0.99627, 25139: 0.98373, 25145: 0.99106}
SEALED_SEEDS = (25131, 25146, 25112)
SEALED_CLAMP_T = {25131: 0.67912, 25146: 0.86785, 25112: 0.99646}
SEALED_RETAIN2_T = {25131: 0.98184, 25146: 0.86785, 25112: 0.99646}
ARMS = ("off", "on64", "clamp", "retain2")
BASELINE = "clamp"
FIXED = "retain2"
RECOVERY = 0.9
FIX_MARGIN = 0.05
REGRESSION_MARGIN = 0.005
TRUTH_SUPPORT_FLOOR = 0.5
ANCHOR_TOLERANCE = 1e-4
H0_TOLERANCE = 1e-9
BURDEN_MAX_SEEDS = 2
BURDEN_MEAN_MARGIN = -0.001
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
V18_SEAL_SHA256 = "36a697c46aba347788df8cc7c8b5bf53bf3ffd98cd26aff4f28e8635ada53d92"
V19_SEAL_SHA256 = "e47b415f0a8b4792275562e033b4cb3b2760af61ebc7301e924df08668a41164"
V19_BUNDLE_SHA256 = "8f20fe824826dc22bbdd32adb45722ca1996cebec15c55c716b8d112208a8328"
PINNED_BINARIES = {
    "off": "565e80d2f79e0627add22922f2ff7c3fffe23129b3864c0463da36b99eed57a7",
    "on64": "27d0c488a975a579c9f7ab518aff0166c37be2831e94405a51076ec6c71d67b7",
    "clamp": "1054dc3dec853a668b1b5da14419102f0a3d5c9eca910cde781b5f5b2091ff32",
    "retain2": "678176c95dffd14a7788fe72ccfdea20325b42d0b414ae19f7d02efa96cf4f57",
}


def umi_case_name(pool, molecules, seed):
    if molecules == 13:
        return f"pcr_jackpot-{pool}-s{seed}"
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed}"


def declared_arms():
    arms = [(f"{arm}-s{seed}", arm, "dense", seed)
            for seed in DENSE_SEEDS for arm in ARMS]
    arms.append((f"retain2-r-s{DENSE_SEEDS[0]}", "retain2", "dense",
                 DENSE_SEEDS[0]))
    for arm in ARMS:
        arms.append((f"{arm}-noumi", arm, "noumi", NOUMI_SEED))
    for seed in NEW_DIAGNOSTIC_SEEDS:
        arms.append((f"retain2-d-s{seed}", "retain2", "diagnostic", seed))
    return arms


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run_arm(binary, case, output, log_path):
    started = time.monotonic()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = subprocess.run(
            [str(binary), "--reads1", str(case / "reads" / "R1.fastq.gz"),
             "--reads2", str(case / "reads" / "R2.fastq.gz"),
             "--output", str(output)],
            env={}, capture_output=True, text=True, check=False,
            timeout=WALL_SECONDS, preexec_fn=limits)
        rc, stderr, stdout = result.returncode, result.stderr, result.stdout
    except subprocess.TimeoutExpired as error:
        rc = "timeout"
        stderr = error.stderr if isinstance(error.stderr, str) else ""
        stdout = error.stdout if isinstance(error.stdout, str) else ""
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).write_text(stderr + stdout)
    record = {"rc": rc,
              "elapsed_seconds": round(time.monotonic() - started, 3),
              "stderr_sha256": hashlib.sha256(
                  Path(log_path).read_bytes()).hexdigest()}
    if output.is_file():
        record["sha256"] = fingerprint(output)
        record["bytes"] = output.stat().st_size
    else:
        record["sha256"] = None
        record["bytes"] = 0
    return record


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


def contig_sequences(path):
    return [seq for _, seq in read_fasta(path)]


def contig_digests(path):
    return [hashlib.sha256(seq.encode()).hexdigest()
            for seq in contig_sequences(path)]


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canonical(sequence):
    return min(sequence, reverse_complement(sequence))


def prefix_extension(base, fixed):
    """Orientation-canonical prefix-extension of one contig."""
    return (fixed.startswith(base)
            or reverse_complement(fixed).startswith(base))


def wiring_failures(base_path, fixed_path):
    base, fixed = contig_sequences(base_path), contig_sequences(fixed_path)
    return [index for index, sequence in enumerate(base)
            if index >= len(fixed) or not prefix_extension(sequence, fixed[index])]


def truth_kmers(case):
    truth = "".join(seq for _, seq in
                    read_fasta(case / "hidden-truth" / "haplotypes.fasta"))
    return canonical_kmers(truth)


def truth_support(sequence, kmers):
    words = canonical_kmers(sequence)
    if not words:
        return 0.0
    return sum(word in kmers for word in words) / len(words)


def _verify_case(case):
    manifest = json.loads((case / "manifest.json").read_text())
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                     "hidden-truth/haplotypes.fasta"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"case digest mismatch: {case}/{relative}")
    return manifest


def ensure_umi_case(data_root, seed, pool, molecules, pairs):
    case = Path(data_root) / umi_case_name(pool, molecules, seed)
    if not (case / "manifest.json").is_file():
        clear_partial(case)
        generate_case(data_root, "pcr_jackpot", seed, pairs,
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool,
                      umi_molecules=molecules)
    manifest = _verify_case(case)
    expected_pairs = molecules if pool == "independent" else pairs
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": pool,
                "seed": seed, "pairs": expected_pairs,
                "umi_molecule_count": molecules}
    for key, value in declared.items():
        if manifest.get(key) != value:
            raise ValueError(f"existing case is not the declared pool: {case} ({key})")
    return case


def diagnostic_case(data_root, v18_root, seed, sealed_manifests):
    name = umi_case_name("jackpot", DENSE_MOLECULES, seed)
    source = Path(v18_root).parent / "data" / name
    target = Path(data_root) / name
    if not (target / "manifest.json").is_file():
        clear_partial(target)
        shutil.copytree(source, target)
    sealed = sealed_manifests[f"dense-{seed}"]
    manifest = json.loads((target / "manifest.json").read_text())
    for key in ("seed", "pairs", "umi_pool", "umi_molecule_count"):
        if manifest.get(key) != sealed.get(key):
            raise ValueError(f"diagnostic manifest field {key} differs for {seed}")
    for relative, digest in sealed["sha256"].items():
        if fingerprint(target / relative) != digest:
            raise ValueError(f"diagnostic sealed digest mismatch: {seed}/{relative}")
    return target


def seal_entries(root):
    entries = {}
    for line in (Path(root) / "out" / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        entries[relative] = digest
    return entries


def sealed_output(root, relative):
    entries = seal_entries(root)
    if relative not in entries:
        raise ValueError(f"no seal entry for {relative}")
    path = Path(root) / "out" / relative
    if fingerprint(path) != entries[relative]:
        raise ValueError(f"sealed digest mismatch: {relative}")
    return path, entries[relative]


def bundle_digest(root, relative):
    for line in (Path(root) / "SHA256SUMS").read_text().splitlines():
        digest, candidate = line.split("  ", 1)
        if candidate == f"./out/{relative}":
            return digest
    raise ValueError(f"no bundle entry for {relative}")


def sealed_v18_clamp(v18_root, seed, case_name):
    return sealed_output(v18_root, f"clamp-s{seed}/{case_name}.fasta")


def sealed_v19_retain2(v19_root, seed, case_name):
    relative = f"retain2-d-s{seed}/{case_name}.fasta"
    path, digest = sealed_output(v19_root, relative)
    if bundle_digest(v19_root, relative) != digest:
        raise ValueError(f"v19 bundle/seal disagree: {relative}")
    return path, digest


def burden_add(case, added_contigs, key, added):
    kmers = truth_kmers(case)
    added[key] = [{"len": len(sequence),
                   "truth_support": truth_support(sequence, kmers)}
                  for sequence in added_contigs]


def h0_accepted(clamp_contigs, fixed_contigs, clamp_t, fixed_t):
    return (len(clamp_contigs) == len(fixed_contigs)
            and all(canonical(a) == canonical(b)
                    for a, b in zip(clamp_contigs, fixed_contigs))
            and abs(clamp_t - fixed_t) <= H0_TOLERANCE)


def decide(fresh, new_diagnostic, sealed, burden, validity_failures):
    def t(row):
        return row["truth31_union_recovery"]

    safety = all(
        t(fresh[seed][FIXED]) >= t(fresh[seed][BASELINE]) - REGRESSION_MARGIN
        and (t(fresh[seed][BASELINE]) < RECOVERY
             or t(fresh[seed][FIXED]) >= RECOVERY)
        for seed in DENSE_SEEDS)
    extra_seeds = sum(
        fresh[seed][FIXED]["contig_count"] > fresh[seed][BASELINE]["contig_count"]
        for seed in DENSE_SEEDS)
    mean_delta = mean(t(fresh[seed][FIXED]) - t(fresh[seed][BASELINE])
                      for seed in DENSE_SEEDS)
    burden_ok = (burden["at_most_one_extra"] and burden["added_truth_supported"]
                 and extra_seeds <= BURDEN_MAX_SEEDS
                 and mean_delta >= BURDEN_MEAN_MARGIN)
    diagnostics_ok = all(
        t(new_diagnostic[seed][FIXED])
        >= t(new_diagnostic[seed][BASELINE]) - REGRESSION_MARGIN
        and (t(new_diagnostic[seed][BASELINE]) < RECOVERY
             or t(new_diagnostic[seed][FIXED]) >= RECOVERY)
        for seed in NEW_DIAGNOSTIC_SEEDS)
    h0 = h0_accepted(sealed[25146]["clamp_contigs"],
                     sealed[25146]["retain2_contigs"],
                     t(sealed[25146]["clamp"]),
                     t(sealed[25146]["retain2"]))
    conditions = {"S-fresh-safety": safety,
                  "B-fresh-burden-acceptable": burden_ok,
                  "D-new-diagnostics-preserved": diagnostics_ok,
                  "H0-46-acceptable": h0}
    if validity_failures:
        verdict = "INVALID"
    elif not (safety and burden_ok and diagnostics_ok):
        verdict = "REGRESSION-FAILS"
    elif h0:
        verdict = "H0-CONFIRMED-46"
    else:
        verdict = "H0-REJECTED-46"
    return {"conditions": conditions,
            "fresh_extra_seed_count": extra_seeds,
            "fresh_mean_delta": mean_delta,
            "verdict": verdict}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--v18-evidence", type=Path, required=True)
    parser.add_argument("--v19-evidence", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--retain2-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "clamp": args.clamp_bin, "retain2": args.retain2_bin}
    v18_root, v19_root = args.v18_evidence, args.v19_evidence
    sealed_manifests = json.loads(
        (v18_root / "out" / "case-manifests.json").read_text())

    cases = {("dense", seed): ensure_umi_case(
        args.data_root, seed, "jackpot", DENSE_MOLECULES, DENSE_PAIRS)
        for seed in DENSE_SEEDS}
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(
        args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    for seed in NEW_DIAGNOSTIC_SEEDS + SEALED_SEEDS:
        cases[("diagnostic", seed)] = diagnostic_case(
            args.data_root, v18_root, seed, sealed_manifests)
    manifests = {f"{kind}-{seed}": json.loads((case / "manifest.json").read_text())
                 for (kind, seed), case in cases.items()}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

    records, case_names = {}, {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            row = json.loads(line)
            output = out_dir / row["label"] / f"{row['case']}.fasta"
            record = row["record"]
            if (output.is_file() and record["sha256"]
                    and fingerprint(output) == record["sha256"]):
                records[row["label"]] = record
                case_names[row["label"]] = row["case"]
    for label, arm, kind, seed in declared_arms():
        case = cases[(kind, seed)]
        case_names[label] = case.name
        if label in records:
            continue
        output = out_dir / label / f"{case.name}.fasta"
        log = out_dir / "logs" / label / f"{case.name}.log"
        record = run_arm(binaries[arm], case, output, log)
        records[label] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"label": label, "arm": arm, "kind": kind,
                                     "seed": seed, "case": case.name,
                                     "record": record}, sort_keys=True) + "\n")
    seal_outputs(out_dir, {(label, case_names[label]): record
                           for label, record in records.items()})
    for line in (out_dir / "SEAL.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        if fingerprint(out_dir / relative) != digest:
            raise ValueError(f"seal mismatch before truth: {relative}")

    def output(label):
        return out_dir / label / f"{case_names[label]}.fasta"

    def scored(label, kind, seed):
        if records[label]["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0, "truth31_union_recovery": 0.0,
                    "sha256": records[label]["sha256"], "rc": records[label]["rc"]}
        result = score_output(cases[(kind, seed)], output(label))
        result["sha256"] = records[label]["sha256"]
        result["rc"] = records[label]["rc"]
        return result

    def sealed_scored(case, path, digest):
        result = score_output(case, path)
        result["sha256"] = digest
        result["rc"] = "sealed"
        return result

    fresh = {seed: {arm: scored(f"{arm}-s{seed}", "dense", seed)
                    for arm in ARMS}
             for seed in DENSE_SEEDS}
    new_diagnostic = {}
    for seed in NEW_DIAGNOSTIC_SEEDS:
        case = cases[("diagnostic", seed)]
        path, digest = sealed_v18_clamp(v18_root, seed, case.name)
        new_diagnostic[seed] = {"clamp": sealed_scored(case, path, digest),
                                "clamp_path": path,
                                "retain2": scored(f"retain2-d-s{seed}",
                                                  "diagnostic", seed)}
    sealed = {}
    for seed in SEALED_SEEDS:
        case = cases[("diagnostic", seed)]
        clamp_path, clamp_digest = sealed_v18_clamp(v18_root, seed, case.name)
        fixed_path, fixed_digest = sealed_v19_retain2(v19_root, seed, case.name)
        sealed[seed] = {"clamp": sealed_scored(case, clamp_path, clamp_digest),
                        "retain2": sealed_scored(case, fixed_path, fixed_digest),
                        "clamp_path": clamp_path, "retain2_path": fixed_path,
                        "clamp_contigs": contig_sequences(clamp_path),
                        "retain2_contigs": contig_sequences(fixed_path)}

    burden = {"at_most_one_extra": True, "added_truth_supported": True,
              "added": {}}
    wiring_fail = []
    for seed in DENSE_SEEDS:
        base, fixed = output(f"{BASELINE}-s{seed}"), output(f"{FIXED}-s{seed}")
        wiring_fail += [f"dense-{seed}-{index}"
                        for index in wiring_failures(base, fixed)]
        base_count = len(contig_sequences(base))
        fixed_contigs = contig_sequences(fixed)
        if len(fixed_contigs) > base_count + 1:
            burden["at_most_one_extra"] = False
        if len(fixed_contigs) > base_count:
            burden_add(cases[("dense", seed)], fixed_contigs[base_count:],
                       f"dense-{seed}", burden["added"])
    for seed in NEW_DIAGNOSTIC_SEEDS:
        case = cases[("diagnostic", seed)]
        base = new_diagnostic[seed]["clamp_path"]
        fixed = output(f"retain2-d-s{seed}")
        wiring_fail += [f"diagnostic-{seed}-{index}"
                        for index in wiring_failures(base, fixed)]
        base_count = len(contig_sequences(base))
        fixed_contigs = contig_sequences(fixed)
        if len(fixed_contigs) > base_count + 1:
            burden["at_most_one_extra"] = False
        if len(fixed_contigs) > base_count:
            burden_add(case, fixed_contigs[base_count:],
                       f"diagnostic-{seed}", burden["added"])
    for seed in SEALED_SEEDS:
        case = cases[("diagnostic", seed)]
        base = sealed[seed]["clamp_path"]
        fixed = sealed[seed]["retain2_path"]
        wiring_fail += [f"sealed-{seed}-{index}"
                        for index in wiring_failures(base, fixed)]
        base_count = len(contig_sequences(base))
        fixed_contigs = contig_sequences(fixed)
        if len(fixed_contigs) > base_count + 1:
            burden["at_most_one_extra"] = False
        if len(fixed_contigs) > base_count:
            burden_add(case, fixed_contigs[base_count:],
                       f"sealed-{seed}", burden["added"])
    for entries in burden["added"].values():
        if any(entry["truth_support"] < TRUTH_SUPPORT_FLOOR for entry in entries):
            burden["added_truth_supported"] = False

    noumi = [records[f"{arm}-noumi"]["sha256"] for arm in ARMS]
    records_lines = (records_path.read_text().splitlines()
                     if records_path.is_file() else [])
    labels_on_disk = [json.loads(line)["label"] for line in records_lines]
    validity_failures = []
    if (len(records) != len(declared_arms())
            or sorted(records) != sorted({label for label, _, _, _ in declared_arms()})
            or len(labels_on_disk) != len(set(labels_on_disk))
            or any(record["rc"] != 0 for record in records.values())):
        validity_failures.append("V0-record-completeness-and-exit")
    if any(fingerprint(binaries[arm]) != digest
           for arm, digest in PINNED_BINARIES.items()):
        validity_failures.append("V0-binary-identity")
    if (records[f"retain2-r-s{DENSE_SEEDS[0]}"]["sha256"]
            != records[f"retain2-s{DENSE_SEEDS[0]}"]["sha256"]):
        validity_failures.append("V2-determinism")
    if not (noumi[0] is not None and len(set(noumi)) == 1):
        validity_failures.append("V3-no-umi-identity")
    if any(fresh[seed]["off"]["truth31_union_recovery"] < 0.5
           for seed in DENSE_SEEDS):
        validity_failures.append("V4-informative-baseline")
    if fingerprint(Path(v18_root) / "out" / "SEAL.sha256") != V18_SEAL_SHA256:
        validity_failures.append("V5-v18-seal-identity")
    if fingerprint(Path(v19_root) / "out" / "SEAL.sha256") != V19_SEAL_SHA256:
        validity_failures.append("V5-v19-seal-identity")
    if fingerprint(Path(v19_root) / "SHA256SUMS") != V19_BUNDLE_SHA256:
        validity_failures.append("V5-v19-bundle-identity")
    for seed in NEW_DIAGNOSTIC_SEEDS:
        if abs(new_diagnostic[seed]["clamp"]["truth31_union_recovery"]
               - NEW_DIAGNOSTIC_CLAMP_T[seed]) > ANCHOR_TOLERANCE:
            validity_failures.append(f"V5-sealed-rescore-{seed}")
    for seed in SEALED_SEEDS:
        if abs(sealed[seed]["clamp"]["truth31_union_recovery"]
               - SEALED_CLAMP_T[seed]) > ANCHOR_TOLERANCE:
            validity_failures.append(f"V5-sealed-clamp-rescore-{seed}")
        if abs(sealed[seed]["retain2"]["truth31_union_recovery"]
               - SEALED_RETAIN2_T[seed]) > ANCHOR_TOLERANCE:
            validity_failures.append(f"V5-sealed-retain2-rescore-{seed}")
    if wiring_fail:
        validity_failures.append("V6-retain-wiring-canonical")
    if not (burden["at_most_one_extra"] and burden["added_truth_supported"]):
        validity_failures.append("V7-burden")
    decision = decide(fresh, new_diagnostic, sealed, burden,
                      validity_failures)
    summary = {
        "schema": "ivanka.canonical-wiring-v20.summary.v1",
        "source_base": "98035bd8",
        "origin_main": "26f83eba",
        "dense_seeds": list(DENSE_SEEDS),
        "new_diagnostic_seeds": list(NEW_DIAGNOSTIC_SEEDS),
        "sealed_seeds": list(SEALED_SEEDS),
        "binaries": {name: fingerprint(path) for name, path in binaries.items()},
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in fresh.items()},
        "new_diagnostic": {str(seed): {arm: row[arm] for arm in
                                       ("clamp", "retain2")}
                           for seed, row in new_diagnostic.items()},
        "sealed": {str(seed): {arm: row[arm] for arm in ("clamp", "retain2")}
                   for seed, row in sealed.items()},
        "means": {arm: mean(fresh[seed][arm]["truth31_union_recovery"]
                            for seed in DENSE_SEEDS) for arm in ARMS},
        "burden": burden,
        "wiring_failures": wiring_fail,
        "conditions": decision["conditions"],
        "fresh_extra_seed_count": decision["fresh_extra_seed_count"],
        "fresh_mean_delta": decision["fresh_mean_delta"],
        "validity_ok": not validity_failures,
        "validity_failures": validity_failures,
        "decision": decision["verdict"],
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "decision": decision["verdict"],
        "conditions": decision["conditions"],
        "validity_failures": validity_failures,
        "fresh_extra_seed_count": decision["fresh_extra_seed_count"],
        "fresh_mean_delta": decision["fresh_mean_delta"],
        "new_diagnostic_T": {str(seed): {
            arm: row[arm]["truth31_union_recovery"]
            for arm in ("clamp", "retain2")}
            for seed, row in new_diagnostic.items()},
        "sealed_T": {str(seed): {
            arm: row[arm]["truth31_union_recovery"]
            for arm in ("clamp", "retain2")}
            for seed, row in sealed.items()},
        "means": summary["means"],
        "burden": burden,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
