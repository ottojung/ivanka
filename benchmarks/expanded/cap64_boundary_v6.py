"""Bounded v6 decision for the single-seed cap-64 dense-jackpot regression.

The binding design is PREDECLARATION-cap64-v6-20261220.md (sha256 recorded in
its .sha256 sidecar and on the Antonina board before any case or arm). Phases
are strictly ordered: generate and verify cases, run the seven declared arms
with reads only, seal every output digest, and only then open hidden truth for
post hoc canonical scoring. The assembler never receives truth, labels, seed,
molecule count, cap or gate arguments; cap variants are separate default-off
builds of the same source.
"""
import argparse
import hashlib
import json
import re
import resource
import subprocess
import time
from pathlib import Path
from statistics import median

from .pcr_jackpot_umi_cap_boundary import copy_scale, ensure_noumi_case
from .pcr_jackpot_umi_molecule import (clear_partial, fingerprint,
                                       score_output, seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

DENSE_SEED = 24000
NOUMI_SEED = 24001
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
NOUMI_PAIRS = 2000
CAPS = (64, 128)
PRIMARY_CAP = 64
PREDECLARATION_SHA256 = (
    "d72b0e6308f19d1ee0f2fe1a6ce5544e65545ce1b187cb1810b93d513cc0148a")
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400

ARMS = (
    ("off", "dense"),
    ("on64", "dense"),
    ("on64r", "dense"),
    ("on128", "dense"),
    ("trace", "dense"),
    ("off", "noumi"),
    ("on64", "noumi"),
)


def dense_case_name(seed=DENSE_SEED):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed:03d}"


def ensure_dense_case(data_root):
    case = Path(data_root) / dense_case_name()
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {
            "synthetic_mode": PCR_JACKPOT_UMI_MODE,
            "umi_pool": "jackpot",
            "seed": DENSE_SEED,
            "pairs": DENSE_PAIRS,
            "umi_molecule_count": DENSE_MOLECULES,
        }
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
        if manifest.get("umi_insert_range") is not None:
            raise ValueError(f"existing case has an insert range: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", DENSE_SEED, DENSE_PAIRS,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
            umi_molecules=DENSE_MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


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
        stderr = (error.stderr or "") if isinstance(error.stderr, str) else ""
        stdout = (error.stdout or "") if isinstance(error.stdout, str) else ""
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


COPYDIST = re.compile(
    r"^COPYDIST entries=(?P<entries>\d+) cap=(?P<cap>\d+) "
    r"maxcopies=(?P<maxcopies>\d+) over=(?P<over>\d+)", re.MULTILINE)
CAP_REASON = re.compile(r"reason=cap\b")


def trace_summary(log_path):
    text = Path(log_path).read_text(errors="replace")
    distributions = [match.groupdict() for match in COPYDIST.finditer(text)]
    cap_lines = [line for line in text.splitlines()
                 if CAP_REASON.search(line)]
    return {
        "copydist": [{key: int(value) for key, value in row.items()}
                     for row in distributions],
        "copydist_count": len(distributions),
        "cap_rejection_lines": len(cap_lines),
        "cap_rejection_lines_sha256": hashlib.sha256(
            "\n".join(cap_lines).encode()).hexdigest(),
        "seed_cap": sum(1 for line in cap_lines
                        if line.startswith("SEEDDEC")),
        "ext_cap": sum(1 for line in cap_lines
                       if line.startswith("EXTDEC")),
    }


def decide(summary):
    reasons = []
    if not summary["determinism_ok"]:
        reasons.append("E1-determinism")
    if not summary["noumi_identity_ok"]:
        reasons.append("E2-no-umi-control")
    if not summary["trace_wiring_ok"]:
        reasons.append("E3-trace-wiring")
    if not summary["arms_ok"]:
        reasons.append("arm-exit")
    if summary["copydist_count"] != 1:
        reasons.append("copydist-summary-count")
    if not summary["baseline_non_degenerate"]:
        reasons.append("baseline-degenerate")
    if reasons:
        return "INVALID", reasons
    dense = summary["dense"]
    copydist = summary["trace"]["copydist"][0]
    binds = (copydist["maxcopies"] > PRIMARY_CAP
             or copydist["over"] > 0
             or summary["trace"]["cap_rejection_lines"] > 0
             or dense["on128"]["sha256"] != dense["on64"]["sha256"])
    if not binds:
        return "EXPECTED-NONBINDING", ["cap-not-binding"]
    under_cap = copydist["entries"] - copydist["over"]
    if (dense["on64"]["contig_count"] == 0 and under_cap >= 1
            and dense["on128"]["contig_count"] >= 1):
        return "DEFECT", ["D1-admissible-but-empty"]
    if (copydist["maxcopies"] <= 128
            and dense["on64"]["truth31_union_recovery"] < 0.5
            and dense["on128"]["truth31_union_recovery"] >= 0.9
            and dense["on128"]["score"] - dense["on64"]["score"] >= 100):
        return "DEFECT", ["D2-catastrophic-truncation"]
    if (dense["on128"]["sha256"] == dense["on64"]["sha256"]
            or dense["on128"]["truth31_union_recovery"]
            <= dense["on64"]["truth31_union_recovery"]):
        return "EXPECTED-NONCAUSAL", ["cap-does-not-recover-truth"]
    if copydist["maxcopies"] > 128:
        return "UNRESOLVED-CAP128-BINDS", ["maxcopies-above-128"]
    return "EXPECTED-TRUNCATION", ["cap-binds-and-truth-improves"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on128-bin", type=Path, required=True)
    parser.add_argument("--trace-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "on64r": args.on64_bin, "on128": args.on128_bin,
                "trace": args.trace_bin}

    dense = ensure_dense_case(args.data_root)
    noumi = ensure_noumi_case(args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    cases = {"dense": dense, "noumi": noumi}
    manifests = {name: json.loads((case / "manifest.json").read_text())
                 for name, case in cases.items()}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")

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
    for arm, case_name in ARMS:
        name = cases[case_name].name
        if (arm, name) in records:
            continue
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        record = run_arm(binaries[arm], cases[case_name], output, log)
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")
    seal_outputs(out_dir, records)

    dense_name = dense.name
    noumi_name = noumi.name

    def record(arm, name):
        return records[(arm, name)]

    def scored(arm, name):
        output = out_dir / arm / f"{name}.fasta"
        if record(arm, name)["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0, "truth31_union_recovery": 0.0}
        return score_output(cases["dense" if name == dense_name else "noumi"],
                            output)

    dense_rows = {}
    for arm in ("off", "on64", "on64r", "on128"):
        result = scored(arm, dense_name)
        result["sha256"] = record(arm, dense_name)["sha256"]
        result["rc"] = record(arm, dense_name)["rc"]
        dense_rows[arm] = result
    trace_row = dict(scored("trace", dense_name))
    trace_row["sha256"] = record("trace", dense_name)["sha256"]
    trace_row["rc"] = record("trace", dense_name)["rc"]
    trace_info = trace_summary(out_dir / "logs" / "trace" / f"{dense_name}.log")
    noumi_off = scored("off", noumi_name)
    noumi_on64 = scored("on64", noumi_name)
    copies = copy_scale(dense)

    summary = {
        "schema": "ivanka.cap64-dense-jackpot-boundary.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "source_tip": "d51527fea82d9a0c5a2e13458b71786adbac980a",
        "origin_main": "6594dd886a76c26c597896ea8e542c1c1617becc",
        "dense_seed": DENSE_SEED, "noumi_seed": NOUMI_SEED,
        "dense_pairs": DENSE_PAIRS, "dense_molecules": DENSE_MOLECULES,
        "binaries": {name: {"path": str(path),
                            "sha256": fingerprint(path)}
                     for name, path in {"off": args.off_bin,
                                        "on64": args.on64_bin,
                                        "on128": args.on128_bin,
                                        "trace": args.trace_bin}.items()},
        "arms": {f"{arm}/{name}": value
                 for (arm, name), value in sorted(records.items())},
        "dense": dense_rows, "trace": trace_info, "trace_arm": trace_row,
        "noumi": {"off": noumi_off, "on64": noumi_on64,
                  "off_sha256": record("off", noumi_name)["sha256"],
                  "on64_sha256": record("on64", noumi_name)["sha256"]},
        "pmax": max(copies), "copies_median": median(copies),
        "copies_max": max(copies),
        "determinism_ok": (record("on64", dense_name)["sha256"]
                           == record("on64r", dense_name)["sha256"]
                           and record("on64", dense_name)["sha256"] is not None),
        "noumi_identity_ok": (record("off", noumi_name)["sha256"]
                              == record("on64", noumi_name)["sha256"]
                              and record("off", noumi_name)["sha256"] is not None),
        "trace_wiring_ok": (record("trace", dense_name)["sha256"]
                            == record("on64", dense_name)["sha256"]
                            and record("trace", dense_name)["sha256"] is not None),
        "arms_ok": all(value["rc"] == 0 for value in records.values()),
        "copydist_count": trace_info["copydist_count"],
        "baseline_non_degenerate": (dense_rows["off"]["contig_count"] >= 1
                                    and dense_rows["off"]["truth31_union_recovery"] >= 0.5),
    }
    decision, reasons = decide(summary)
    summary["decision"] = decision
    summary["reasons"] = reasons
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"decision": decision, "reasons": reasons,
                      "copydist": trace_info["copydist"],
                      "seed_cap": trace_info["seed_cap"],
                      "ext_cap": trace_info["ext_cap"],
                      "dense": {arm: {key: row[key] for key in
                                      ("score", "truth31_union_recovery",
                                       "contig_count", "sha256")}
                                for arm, row in dense_rows.items()},
                      "trace_sha256": trace_row["sha256"],
                      "noumi_identity_ok": summary["noumi_identity_ok"],
                      "determinism_ok": summary["determinism_ok"],
                      "pmax": summary["pmax"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
