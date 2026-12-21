"""Bounded v19 assigned-denominator repair experiment.

The binding design is PREDECLARATION-assigned-repair-v19-20261221.md
(sha256 428fadbb...). Phases are strictly ordered: generate and verify the
declared cases, run the declared arms with reads only, seal every output
digest, and only then open hidden truth for post hoc canonical scoring.

The question is whether the existing default-off assigned-denominator
supplementary rule repairs the blanket-clamp truncations that v18 measured on
25131 and 25146, without adding burden on a fresh dense panel.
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

DENSE_SEEDS = tuple(range(25200, 25212))
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
NOUMI_SEED = 25212
NOUMI_PAIRS = 2000
DIAGNOSTIC_SEEDS = (25131, 25146, 25112)
DIAGNOSTIC_CLAMP_T = {25131: 0.67912, 25146: 0.86785, 25112: 0.99646}
ARMS = ("off", "on64", "clamp", "retain2")
BASELINE = "clamp"
FIXED = "retain2"
RECOVERY = 0.9
FIX_MARGIN = 0.05
REGRESSION_MARGIN = 0.005
TRUTH_SUPPORT_FLOOR = 0.5
ANCHOR_TOLERANCE = 1e-4
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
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
    for seed in DIAGNOSTIC_SEEDS:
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


def contig_digests(path):
    return [hashlib.sha256(seq.encode()).hexdigest()
            for _, seq in read_fasta(path)]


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


def sealed_clamp(v18_root, seed, case_name):
    seal = Path(v18_root) / "out" / "SEAL.sha256"
    wanted = f"clamp-s{seed}/{case_name}.fasta"
    digest = None
    for line in seal.read_text().splitlines():
        candidate, relative = line.split("  ", 1)
        if relative == wanted:
            digest = candidate
    if digest is None:
        raise ValueError(f"no v18 seal entry for {wanted}")
    path = Path(v18_root) / "out" / f"clamp-s{seed}" / f"{case_name}.fasta"
    if fingerprint(path) != digest:
        raise ValueError(f"v18 sealed clamp digest mismatch: {wanted}")
    return path, digest


def decide(per_seed, diagnostic, burden, validity_failures):
    def t(row):
        return row["truth31_union_recovery"]

    def repair(seed):
        return (t(diagnostic[seed]["retain2"]) >= RECOVERY
                and t(diagnostic[seed]["retain2"])
                >= t(diagnostic[seed]["clamp"]) + FIX_MARGIN)

    r1, r2 = repair(25131), repair(25146)
    safety = all(
        t(per_seed[seed][FIXED]) >= t(per_seed[seed][BASELINE]) - REGRESSION_MARGIN
        and (t(per_seed[seed][BASELINE]) < RECOVERY
             or t(per_seed[seed][FIXED]) >= RECOVERY)
        for seed in DENSE_SEEDS)
    burden_ok = (burden[FIXED]["at_most_one_extra"]
                 and burden[FIXED]["added_truth_supported"])
    conditions = {"R1-repair-25131": r1, "R2-repair-25146": r2,
                  "S-fresh-safety": safety, "B-burden": burden_ok}
    if validity_failures:
        verdict = "INVALID"
    elif not (safety and burden_ok):
        verdict = "REGRESSION-FAILS"
    elif r1 and r2:
        verdict = "REPAIR-GO"
    elif r1 or r2:
        verdict = "REPAIR-PARTIAL"
    else:
        verdict = "REPAIR-NOT-SUPPORTED"
    return {"conditions": conditions, "verdict": verdict}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--v18-evidence", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--retain2-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "clamp": args.clamp_bin, "retain2": args.retain2_bin}
    v18_root = args.v18_evidence
    sealed_manifests = json.loads(
        (v18_root / "out" / "case-manifests.json").read_text())

    cases = {("dense", seed): ensure_umi_case(
        args.data_root, seed, "jackpot", DENSE_MOLECULES, DENSE_PAIRS)
        for seed in DENSE_SEEDS}
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(
        args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    for seed in DIAGNOSTIC_SEEDS:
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

    per_seed = {seed: {arm: scored(f"{arm}-s{seed}", "dense", seed)
                       for arm in ARMS}
                for seed in DENSE_SEEDS}
    diagnostic = {}
    for seed in DIAGNOSTIC_SEEDS:
        path, digest = sealed_clamp(v18_root, seed, cases[("diagnostic", seed)].name)
        clamp_row = score_output(cases[("diagnostic", seed)], path)
        clamp_row["sha256"] = digest
        clamp_row["rc"] = 0
        diagnostic[seed] = {"clamp": clamp_row,
                            "retain2": scored(f"retain2-d-s{seed}",
                                              "diagnostic", seed)}

    burden = {FIXED: {"at_most_one_extra": True,
                      "added_truth_supported": True, "added": {}}}
    prefix_failures = []
    for seed in DENSE_SEEDS:
        base = output(f"{BASELINE}-s{seed}")
        fixed = output(f"{FIXED}-s{seed}")
        base_digests, fixed_digests = contig_digests(base), contig_digests(fixed)
        if fixed_digests[:len(base_digests)] != base_digests:
            prefix_failures.append(f"dense-{seed}")
        if len(fixed_digests) > len(base_digests) + 1:
            burden[FIXED]["at_most_one_extra"] = False
        if len(fixed_digests) > len(base_digests):
            kmers = truth_kmers(cases[("dense", seed)])
            added = read_fasta(fixed)[len(base_digests):]
            burden[FIXED]["added"][f"dense-{seed}"] = [
                {"len": len(seq), "truth_support": truth_support(seq, kmers)}
                for _, seq in added]
    for seed in DIAGNOSTIC_SEEDS:
        case = cases[("diagnostic", seed)]
        base_path, _ = sealed_clamp(v18_root, seed, case.name)
        base_digests = contig_digests(base_path)
        fixed_digests = contig_digests(output(f"retain2-d-s{seed}"))
        if fixed_digests[:len(base_digests)] != base_digests:
            prefix_failures.append(f"diagnostic-{seed}")
        if len(fixed_digests) > len(base_digests) + 1:
            burden[FIXED]["at_most_one_extra"] = False
        if len(fixed_digests) > len(base_digests):
            kmers = truth_kmers(case)
            added = read_fasta(output(f"retain2-d-s{seed}"))[len(base_digests):]
            burden[FIXED]["added"][f"diagnostic-{seed}"] = [
                {"len": len(seq), "truth_support": truth_support(seq, kmers)}
                for _, seq in added]
    for entries in burden[FIXED]["added"].values():
        if any(entry["truth_support"] < TRUTH_SUPPORT_FLOOR for entry in entries):
            burden[FIXED]["added_truth_supported"] = False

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
    if any(per_seed[seed]["off"]["truth31_union_recovery"] < 0.5
           for seed in DENSE_SEEDS):
        validity_failures.append("V4-informative-baseline")
    for seed in DIAGNOSTIC_SEEDS:
        if abs(diagnostic[seed]["clamp"]["truth31_union_recovery"]
               - DIAGNOSTIC_CLAMP_T[seed]) > ANCHOR_TOLERANCE:
            validity_failures.append(f"V5-sealed-rescore-{seed}")
    if prefix_failures:
        validity_failures.append("V6-retain-wiring")
    if not (burden[FIXED]["at_most_one_extra"]
            and burden[FIXED]["added_truth_supported"]):
        validity_failures.append("V7-burden")
    decision = decide(per_seed, diagnostic, burden, validity_failures)
    summary = {
        "schema": "ivanka.assigned-repair-v19.summary.v1",
        "source_base": "98035bd8",
        "origin_main": "d3690de3",
        "dense_seeds": list(DENSE_SEEDS),
        "diagnostic_seeds": list(DIAGNOSTIC_SEEDS),
        "binaries": {name: fingerprint(path) for name, path in binaries.items()},
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in per_seed.items()},
        "diagnostic": {str(seed): row for seed, row in diagnostic.items()},
        "means": {arm: mean(per_seed[seed][arm]["truth31_union_recovery"]
                            for seed in DENSE_SEEDS) for arm in ARMS},
        "burden": burden,
        "prefix_failures": prefix_failures,
        "conditions": decision["conditions"],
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
        "diagnostic_T": {str(seed): {
            arm: row[arm]["truth31_union_recovery"]
            for arm in ("clamp", "retain2")}
            for seed, row in diagnostic.items()},
        "means": summary["means"],
        "burden": burden,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
