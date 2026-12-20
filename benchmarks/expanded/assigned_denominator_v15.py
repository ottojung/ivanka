"""Bounded v15 assigned-denominator supplementary-path fix experiment.

The binding design is PREDECLARATION-assigned-denominator-v15-20261220.md (sha256
posted on the Antonina board before any v14 case generation or v14 assembler
arm). Phases are strictly ordered: generate and verify the declared cases,
run the declared arms with reads only, seal every output digest, and only then
open hidden truth for post hoc canonical scoring and the burden check.

v14 conditioned the supplementary boundary on assigned pairs but the path
stayed unreachable because the primary-support branch also divided by every
distinct pair identity. This experiment conditions BOTH decisions on assigned
pairs, keeping the inherited absolute floor of 100.
"""
import argparse
import hashlib
import json
import resource
import subprocess
import time
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_cap_boundary import ensure_noumi_case
from .pcr_jackpot_umi_molecule import (canonical_kmers, clear_partial,
                                      fingerprint, score_output, seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

DENSE_SEEDS = (24800, 24801, 24802, 24803, 24804, 24805)
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
INDEPENDENT_DENSE_SEED = 24810
INDEPENDENT_WIDE_SEED = 24811
INDEPENDENT_WIDE_MOLECULES = 2000
MIXTURE_SEED = 24820
MIXTURE_MOLECULES = 520
MIXTURE_LADDER = (800, 80, 40)
MIXTURE_STRATUM = 13
MIXTURE_PAIRS = ((MIXTURE_MOLECULES - MIXTURE_STRATUM * len(MIXTURE_LADDER))
                 + MIXTURE_STRATUM * sum(MIXTURE_LADDER))
NOUMI_SEED = 24821
NOUMI_PAIRS = 2000
DIAGNOSTIC_SEED = 24415
DIAGNOSTIC_CASE = Path(
    "/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/data"
    "/pcr_jackpot-jackpot-m520-s24415")
DIAGNOSTIC_R1 = "c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858"
DIAGNOSTIC_R2 = "e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9"
V11_EVIDENCE = Path("/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/evidence")
V11_CASE = "pcr_jackpot-jackpot-m520-s24415"
SEALED_24415 = {"off": 0.9962585741010185, "clamp": 0.817397630430264}
SEALED_CLAMP_SHA = "33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664"
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
RECOVERY = 0.9
BASELINE_FLOOR = 0.5
FIX_MARGIN = 0.05
REGRESSION_MARGIN = 0.005
CONTROL_MARGIN = 0.01
TRUTH_SUPPORT_FLOOR = 0.5


def umi_case_name(pool, molecules, seed):
    if molecules == 13:
        return f"pcr_jackpot-{pool}-s{seed}"
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed}"


def dense_case_name(seed):
    return umi_case_name("jackpot", DENSE_MOLECULES, seed)


def declared_arms():
    arms = []
    for seed in DENSE_SEEDS:
        for arm in ("off", "clamp", "retain2"):
            arms.append((f"{arm}-s{seed}", arm, "dense", seed))
    arms.append((f"retain2-r-s{DENSE_SEEDS[0]}", "retain2", "dense", DENSE_SEEDS[0]))
    for seed, kind in ((INDEPENDENT_DENSE_SEED, "indep-dense"),
                       (INDEPENDENT_WIDE_SEED, "indep-wide")):
        for arm in ("off", "clamp", "retain2"):
            arms.append((f"{arm}-{kind}", arm, kind, seed))
    for arm in ("off", "clamp", "retain2"):
        arms.append((f"{arm}-mixture", arm, "mixture", MIXTURE_SEED))
    for arm in ("off", "clamp", "retain2"):
        arms.append((f"{arm}-noumi", arm, "noumi", NOUMI_SEED))
    arms.append(("retain2-s24415", "retain2", "diagnostic", DIAGNOSTIC_SEED))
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


def contig_record_digests(path):
    return [hashlib.sha256(f">{name}\n{seq}\n".encode()).hexdigest()
            for name, seq in read_fasta(path)]


def truth_kmers(case):
    truth = "".join(seq for _, seq in read_fasta(case / "hidden-truth" / "haplotypes.fasta"))
    return canonical_kmers(truth)


def truth_support(sequence, kmers):
    words = canonical_kmers(sequence)
    if not words:
        return 0.0
    return sum(word in kmers for word in words) / len(words)


def _verify_reads(case):
    manifest = json.loads((case / "manifest.json").read_text())
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return manifest


def ensure_umi_case(data_root, seed, pool, molecules, pairs):
    case = Path(data_root) / umi_case_name(pool, molecules, seed)
    if not (case / "manifest.json").is_file():
        clear_partial(case)
        generate_case(data_root, "pcr_jackpot", seed, pairs,
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool,
                      umi_molecules=molecules)
    manifest = _verify_reads(case)
    expected_pairs = molecules if pool == "independent" else pairs
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": pool,
                "seed": seed, "pairs": expected_pairs,
                "umi_molecule_count": molecules}
    for key, value in declared.items():
        if manifest.get(key) != value:
            raise ValueError(f"existing case is not the declared pool: {case} ({key})")
    return case


def diagnostic_case():
    manifest = _verify_reads(DIAGNOSTIC_CASE)
    if (manifest["sha256"]["reads/R1.fastq.gz"] != DIAGNOSTIC_R1
            or manifest["sha256"]["reads/R2.fastq.gz"] != DIAGNOSTIC_R2):
        raise ValueError("diagnostic 24415 reads do not match the sealed v11 manifest")
    return DIAGNOSTIC_CASE


def _t(row):
    return row["truth31_union_recovery"]


def go_rule(per_seed, controls, mixture, diagnostic, burden):
    conditions = {
        "G1-diagnostic-recovery": (
            diagnostic["retain2"]["truth31_union_recovery"] >= RECOVERY
            and diagnostic["retain2"]["truth31_union_recovery"]
            >= SEALED_24415["clamp"] + FIX_MARGIN),
        "G2-no-dense-regression": all(
            _t(per_seed[seed]["retain2"]) >= _t(per_seed[seed]["clamp"]) - REGRESSION_MARGIN
            and (_t(per_seed[seed]["clamp"]) < RECOVERY
                 or _t(per_seed[seed]["retain2"]) >= RECOVERY)
            for seed in DENSE_SEEDS),
        "G3-positive-controls": all(
            _t(controls[name]["retain2"]) >= RECOVERY
            and _t(controls[name]["retain2"]) >= _t(controls[name]["clamp"]) - CONTROL_MARGIN
            for name in ("indep-dense", "indep-wide")),
        "G4-mixture": _t(mixture["retain2"]) >= _t(mixture["off"]) - REGRESSION_MARGIN,
        "G5-bounded-honest-burden": (
            burden["at_most_one_extra"]
            and burden["added_truth_supported"]),
    }
    return conditions, all(conditions.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--retain2-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "clamp": args.clamp_bin,
                "retain2": args.retain2_bin}

    cases = {("dense", seed): ensure_umi_case(
        args.data_root, seed, "jackpot", DENSE_MOLECULES, DENSE_PAIRS)
        for seed in DENSE_SEEDS}
    cases[("indep-dense", INDEPENDENT_DENSE_SEED)] = ensure_umi_case(
        args.data_root, INDEPENDENT_DENSE_SEED, "independent", DENSE_MOLECULES, DENSE_PAIRS)
    cases[("indep-wide", INDEPENDENT_WIDE_SEED)] = ensure_umi_case(
        args.data_root, INDEPENDENT_WIDE_SEED, "independent",
        INDEPENDENT_WIDE_MOLECULES, DENSE_PAIRS)
    cases[("mixture", MIXTURE_SEED)] = ensure_umi_case(
        args.data_root, MIXTURE_SEED, "mixture", MIXTURE_MOLECULES, MIXTURE_PAIRS)
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    cases[("diagnostic", DIAGNOSTIC_SEED)] = diagnostic_case()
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
        case = cases[(kind, seed)]
        if records[label]["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0, "truth31_union_recovery": 0.0,
                    "sha256": records[label]["sha256"], "rc": records[label]["rc"]}
        result = score_output(case, output(label))
        result["sha256"] = records[label]["sha256"]
        result["rc"] = records[label]["rc"]
        return result

    per_seed = {seed: {arm: scored(f"{arm}-s{seed}", "dense", seed)
                       for arm in ("off", "clamp", "retain2")}
                for seed in DENSE_SEEDS}
    controls = {
        "indep-dense": {arm: scored(f"{arm}-indep-dense", "indep-dense",
                                   INDEPENDENT_DENSE_SEED)
                        for arm in ("off", "clamp", "retain2")},
        "indep-wide": {arm: scored(f"{arm}-indep-wide", "indep-wide",
                                  INDEPENDENT_WIDE_SEED)
                       for arm in ("off", "clamp", "retain2")},
    }
    mixture = {arm: scored(f"{arm}-mixture", "mixture", MIXTURE_SEED)
               for arm in ("off", "clamp", "retain2")}
    diagnostic = {"retain2": scored("retain2-s24415", "diagnostic", DIAGNOSTIC_SEED)}
    sealed_v11 = {}
    for arm, expected in SEALED_24415.items():
        fasta = V11_EVIDENCE / "out" / f"{arm}-s24415" / f"{V11_CASE}.fasta"
        row = score_output(DIAGNOSTIC_CASE, fasta)
        sealed_v11[arm] = {"T": row["truth31_union_recovery"],
                           "expected": expected,
                           "ok": abs(row["truth31_union_recovery"] - expected) <= 1e-5}

    pairs = [(label, kind, seed) for label, _, kind, seed in declared_arms()
             if kind != "diagnostic"]
    burden = {"at_most_one_extra": True, "added_truth_supported": True,
              "added": {}}
    prefix_failures = []
    for label, kind, seed in pairs:
        if not label.startswith("retain2-") or label.startswith("retain2-r"):
            continue
        clamp_label = ("clamp-" + label.split("-", 1)[1])
        if records[label]["rc"] != 0 or records[clamp_label]["rc"] != 0:
            continue
        clamp_digests = contig_digests(output(clamp_label))
        retain_digests = contig_digests(output(label))
        if retain_digests[:len(clamp_digests)] != clamp_digests:
            prefix_failures.append(label)
        if len(retain_digests) > len(clamp_digests) + 1:
            burden["at_most_one_extra"] = False
        if len(retain_digests) > len(clamp_digests):
            kmers = truth_kmers(cases[(kind, seed)])
            added = read_fasta(output(label))[len(clamp_digests):]
            burden["added"][label] = [
                {"len": len(seq), "truth_support": truth_support(seq, kmers)}
                for _, seq in added]
            if any(entry["truth_support"] < TRUTH_SUPPORT_FLOOR
                   for entry in burden["added"][label]):
                burden["added_truth_supported"] = False
    retain_24415 = read_fasta(output("retain2-s24415"))
    support_24415 = (truth_support(retain_24415[1][1], truth_kmers(DIAGNOSTIC_CASE))
                     if len(retain_24415) > 1 else 0.0)
    if (len(retain_24415) != 2
            or contig_record_digests(output("retain2-s24415"))[0] != SEALED_CLAMP_SHA
            or support_24415 < TRUTH_SUPPORT_FLOOR):
        prefix_failures.append("retain2-s24415-structure")

    noumi = [records[f"{arm}-noumi"]["sha256"] for arm in ("off", "clamp", "retain2")]
    validity_failures = []
    if len(records) != len(declared_arms()) or any(record["rc"] != 0
                                                  for record in records.values()):
        validity_failures.append("V0-record-completeness-and-exit")
    if (records[f"retain2-r-s{DENSE_SEEDS[0]}"]["sha256"]
            != records[f"retain2-s{DENSE_SEEDS[0]}"]["sha256"]):
        validity_failures.append("V2-determinism")
    if not (noumi[0] is not None and len(set(noumi)) == 1):
        validity_failures.append("V3-no-umi-identity")
    if (any(_t(per_seed[seed]["off"]) < BASELINE_FLOOR for seed in DENSE_SEEDS)
            or _t(mixture["off"]) < BASELINE_FLOOR
            or _t(controls["indep-dense"]["clamp"]) < BASELINE_FLOOR
            or _t(controls["indep-wide"]["clamp"]) < BASELINE_FLOOR):
        validity_failures.append("V4-informative-baselines")
    if prefix_failures:
        validity_failures.append("V6-retain-wiring")
    if not all(row["ok"] for row in sealed_v11.values()):
        validity_failures.append("V7-sealed-rescore")
    conditions, go = go_rule(per_seed, controls, mixture, diagnostic, burden)
    decision = ("INVALID" if validity_failures else "GO" if go else "NO-GO")
    summary = {
        "schema": "ivanka.assigned-denominator-v15.summary.v1",
        "source_base": "ca8be3b1",
        "origin_main": "b8b3c859e8dbc1f58fa7a298b440a22ef428ae4e",
        "dense_seeds": list(DENSE_SEEDS),
        "binaries": {name: fingerprint(path) for name, path in binaries.items()},
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in per_seed.items()},
        "controls": controls,
        "mixture": mixture,
        "diagnostic": diagnostic,
        "sealed_v11_24415": sealed_v11,
        "burden": burden,
        "prefix_failures": prefix_failures,
        "means": {arm: mean(_t(per_seed[seed][arm]) for seed in DENSE_SEEDS)
                  for arm in ("off", "clamp", "retain2")},
        "conditions": conditions,
        "validity_ok": not validity_failures,
        "validity_failures": validity_failures,
        "decision": decision,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "decision": decision,
        "conditions": conditions,
        "validity_failures": validity_failures,
        "means": summary["means"],
        "diagnostic_T": diagnostic["retain2"]["truth31_union_recovery"],
        "burden": burden,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
