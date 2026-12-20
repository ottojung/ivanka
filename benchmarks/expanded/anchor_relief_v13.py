"""Bounded v13 anchored-extension-relief fix experiment.

The binding design is PREDECLARATION-anchor-relief-v13-20261220.md (sha256
posted on the Antonina board before any v13 case generation or v13 assembler
arm). Phases are strictly ordered: generate and verify the declared cases,
run the declared arms with reads only, seal every output digest, and only then
open hidden truth for post hoc canonical scoring.

v12 established RELIEF-CAP-INVARIANT: the extension gate's relief semantics,
not the exact cap value, cause the 24415 truncation. The new default-off
feature `umi-copy-extension-anchor-experiment` keeps a clamped over-cap group
from pairing with another over-cap group; at least one member of the pair
must be within the cap without clamping.
"""
import argparse
import hashlib
import json
import re
import resource
import subprocess
import time
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_cap_boundary import ensure_noumi_case
from .pcr_jackpot_umi_molecule import (clear_partial, fingerprint,
                                      score_output, seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

DENSE_SEEDS = (24600, 24601, 24602, 24603, 24604, 24605)
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
INDEPENDENT_DENSE_SEED = 24610
INDEPENDENT_SEED = 24611
MIXTURE_SEED = 24620
MIXTURE_MOLECULES = 520
MIXTURE_LADDER = (800, 80, 40)
MIXTURE_STRATUM = 13
MIXTURE_PAIRS = ((MIXTURE_MOLECULES - MIXTURE_STRATUM * len(MIXTURE_LADDER))
                 + MIXTURE_STRATUM * sum(MIXTURE_LADDER))
NOUMI_SEED = 24621
NOUMI_PAIRS = 2000
DIAGNOSTIC_SEED = 24415
DIAGNOSTIC_CASE = Path(
    "/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/data"
    "/pcr_jackpot-jackpot-m520-s24415")
DIAGNOSTIC_R1 = "c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858"
DIAGNOSTIC_R2 = "e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9"
V11_EVIDENCE = Path("/workspace/J0ovz9Xr-x0Ksvf-jackpot-v11-20261220/evidence")
SEALED_24415 = {"off": 0.9962585741010185, "clamp": 0.817397630430264,
                "on64": 0.9962585741010185}
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
RECOVERY = 0.9
BASELINE_FLOOR = 0.5
FIX_MARGIN = 0.05
REGRESSION_MARGIN = 0.005
CONTROL_MARGIN = 0.01
AGGREGATE_MARGIN = 0.002


def dense_case_name(seed):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}"


def umi_case_name(pool, molecules, seed):
    if molecules == 13:
        return f"pcr_jackpot-{pool}-s{seed}"
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed}"


def mixture_case_name():
    return umi_case_name("mixture", MIXTURE_MOLECULES, MIXTURE_SEED)


def independent_case_name(molecules, seed):
    return umi_case_name("independent", molecules, seed)


def declared_arms():
    arms = []
    for seed in DENSE_SEEDS:
        for arm in ("off", "on64", "clamp", "anchor"):
            arms.append((f"{arm}-s{seed}", arm, "dense", seed))
    arms.append((f"anchor-r-s{DENSE_SEEDS[0]}", "anchor", "dense", DENSE_SEEDS[0]))
    for seed, kind in ((INDEPENDENT_DENSE_SEED, "indep-dense"),
                       (INDEPENDENT_SEED, "indep")):
        for arm in ("off", "clamp", "anchor"):
            arms.append((f"{arm}-{kind}", arm, kind, seed))
    for arm in ("off", "clamp", "anchor"):
        arms.append((f"{arm}-mixture", arm, "mixture", MIXTURE_SEED))
    for arm in ("off", "on64", "clamp", "anchor"):
        arms.append((f"{arm}-noumi", arm, "noumi", NOUMI_SEED))
    arms.append(("anchor-s24415", "anchor", "diagnostic", DIAGNOSTIC_SEED))
    arms.append(("anchor-trace-s24415", "anchor_trace", "diagnostic", DIAGNOSTIC_SEED))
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


EXTALL = re.compile(
    r"^EXTALL accepted=(?P<accepted>true|false) cap=(?P<cap>\d+) "
    r"entries=(?P<entries>\d+) molecules=(?P<molecules>\d+) "
    r"coordinates=(?P<coordinates>\d+) maxcopies=(?P<maxcopies>\d+) "
    r"over=(?P<over>\d+)", re.MULTILINE)


def extall_summary(log_path):
    records = [{key: (value if key == "accepted" else int(value))
                for key, value in match.groupdict().items()}
               for match in EXTALL.finditer(Path(log_path).read_text(errors="replace"))]
    rejected = [row for row in records if row["accepted"] == "false"]
    return {"records": len(records),
            "accepted": sum(row["accepted"] == "true" for row in records),
            "rejected": len(rejected),
            "anchor_refusals": sum(row["entries"] >= 2 and row["over"] >= 2
                                   for row in rejected)}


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


def go_rule(per_seed, controls, mixture, diagnostic):
    conditions = {
        "G1-diagnostic-recovery": (
            diagnostic["anchor"]["truth31_union_recovery"] >= RECOVERY
            and diagnostic["anchor"]["truth31_union_recovery"]
            >= SEALED_24415["clamp"] + FIX_MARGIN),
        "G2-no-fresh-regression": all(
            _t(per_seed[seed]["anchor"]) >= _t(per_seed[seed]["clamp"]) - REGRESSION_MARGIN
            and (_t(per_seed[seed]["clamp"]) < RECOVERY
                 or _t(per_seed[seed]["anchor"]) >= RECOVERY)
            for seed in DENSE_SEEDS),
        "G3-positive-controls": all(
            _t(controls[name]["anchor"]) >= RECOVERY
            and _t(controls[name]["anchor"]) >= _t(controls[name]["clamp"]) - CONTROL_MARGIN
            for name in ("indep-dense", "indep")),
        "G4-mixture": _t(mixture["anchor"]) >= _t(mixture["off"]) - REGRESSION_MARGIN,
        "G5-aggregate": (
            mean(_t(per_seed[seed]["anchor"]) for seed in DENSE_SEEDS)
            >= mean(_t(per_seed[seed]["clamp"]) for seed in DENSE_SEEDS)
            - AGGREGATE_MARGIN),
    }
    return conditions, all(conditions.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--anchor-bin", type=Path, required=True)
    parser.add_argument("--anchor-trace-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "clamp": args.clamp_bin, "anchor": args.anchor_bin,
                "anchor_trace": args.anchor_trace_bin}

    cases = {("dense", seed): ensure_umi_case(
        args.data_root, seed, "jackpot", DENSE_MOLECULES, DENSE_PAIRS)
        for seed in DENSE_SEEDS}
    cases[("indep-dense", INDEPENDENT_DENSE_SEED)] = ensure_umi_case(
        args.data_root, INDEPENDENT_DENSE_SEED, "independent", DENSE_MOLECULES, DENSE_PAIRS)
    cases[("indep", INDEPENDENT_SEED)] = ensure_umi_case(
        args.data_root, INDEPENDENT_SEED, "independent", 13, DENSE_PAIRS)
    cases[("mixture", MIXTURE_SEED)] = ensure_umi_case(
        args.data_root, MIXTURE_SEED, "mixture", MIXTURE_MOLECULES, MIXTURE_PAIRS)
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(
        args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    cases[("diagnostic", DIAGNOSTIC_SEED)] = diagnostic_case()
    manifests = {f"{kind}-{seed}": json.loads((case / "manifest.json").read_text())
                 for (kind, seed), case in cases.items()}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

    records = {}
    case_names = {}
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

    def scored(label, kind, seed):
        case = cases[(kind, seed)]
        if records[label]["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0, "truth31_union_recovery": 0.0,
                    "sha256": records[label]["sha256"],
                    "rc": records[label]["rc"]}
        result = score_output(case, out_dir / label / f"{case.name}.fasta")
        result["sha256"] = records[label]["sha256"]
        result["rc"] = records[label]["rc"]
        return result

    per_seed = {seed: {arm: scored(f"{arm}-s{seed}", "dense", seed)
                       for arm in ("off", "on64", "clamp", "anchor")}
                for seed in DENSE_SEEDS}
    controls = {
        "indep-dense": {arm: scored(f"{arm}-indep-dense", "indep-dense",
                                   INDEPENDENT_DENSE_SEED)
                        for arm in ("off", "clamp", "anchor")},
        "indep": {arm: scored(f"{arm}-indep", "indep", INDEPENDENT_SEED)
                  for arm in ("off", "clamp", "anchor")},
    }
    mixture = {arm: scored(f"{arm}-mixture", "mixture", MIXTURE_SEED)
               for arm in ("off", "clamp", "anchor")}
    diagnostic = {"anchor": scored("anchor-s24415", "diagnostic", DIAGNOSTIC_SEED),
                  "anchor_trace": scored("anchor-trace-s24415", "diagnostic",
                                         DIAGNOSTIC_SEED)}
    sealed_v11 = {}
    for arm, expected in SEALED_24415.items():
        fasta = V11_EVIDENCE / "out" / f"{arm}-s24415" / (
            "pcr_jackpot-jackpot-m520-s24415.fasta")
        row = score_output(DIAGNOSTIC_CASE, fasta)
        sealed_v11[arm] = {"T": row["truth31_union_recovery"],
                           "expected": expected,
                           "ok": abs(row["truth31_union_recovery"] - expected) <= 1e-5}

    trace = extall_summary(out_dir / "logs" / "anchor-trace-s24415" /
                           "pcr_jackpot-jackpot-m520-s24415.log")
    noumi = [records[f"{arm}-noumi"]["sha256"]
             for arm in ("off", "on64", "clamp", "anchor")]
    binary_digests = {name: fingerprint(path) for name, path in binaries.items()}
    validity_failures = []
    if len(records) != len(declared_arms()) or any(record["rc"] != 0
                                                  for record in records.values()):
        validity_failures.append("V0/V1-record-completeness-and-exit")
    if (records[f"anchor-r-s{DENSE_SEEDS[0]}"]["sha256"]
            != records[f"anchor-s{DENSE_SEEDS[0]}"]["sha256"]
            or records[f"anchor-s{DENSE_SEEDS[0]}"]["sha256"] is None):
        validity_failures.append("V2-determinism")
    if not (noumi[0] is not None and len(set(noumi)) == 1):
        validity_failures.append("V3-no-umi-identity")
    if (any(_t(per_seed[seed]["off"]) < BASELINE_FLOOR for seed in DENSE_SEEDS)
            or _t(controls["indep-dense"]["off"]) < BASELINE_FLOOR
            or _t(controls["indep"]["off"]) < BASELINE_FLOOR
            or _t(mixture["off"]) < BASELINE_FLOOR):
        validity_failures.append("V4-baseline-informative")
    if (trace["anchor_refusals"] < 1
            or diagnostic["anchor"]["sha256"] != diagnostic["anchor_trace"]["sha256"]):
        validity_failures.append("V6-anchor-wiring")
    if not all(row["ok"] for row in sealed_v11.values()):
        validity_failures.append("V7-sealed-rescore")
    conditions, go = go_rule(per_seed, controls, mixture, diagnostic)
    if validity_failures:
        decision = "INVALID"
    elif go:
        decision = "GO"
    else:
        decision = "NO-GO"
    summary = {
        "schema": "ivanka.anchor-relief-v13.summary.v1",
        "source_base": "66d9b9c6db047a7eafaa8db5d85f7d150bb283ab",
        "origin_main": "b8b3c859e8dbc1f58fa7a298b440a22ef428ae4e",
        "dense_seeds": list(DENSE_SEEDS),
        "binaries": binary_digests,
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in per_seed.items()},
        "controls": controls,
        "mixture": mixture,
        "diagnostic": diagnostic,
        "sealed_v11_24415": sealed_v11,
        "anchor_trace": trace,
        "means": {arm: mean(_t(per_seed[seed][arm]) for seed in DENSE_SEEDS)
                  for arm in ("off", "on64", "clamp", "anchor")},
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
        "diagnostic_T": {arm: row["truth31_union_recovery"]
                         for arm, row in diagnostic.items()},
        "sealed_v11_24415": sealed_v11,
        "anchor_trace": trace,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
