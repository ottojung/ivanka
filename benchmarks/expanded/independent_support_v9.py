"""Bounded v9 A/B of independent-placement seed support under PCR jackpots.

The binding design is PREDECLARATION-independent-support-v9-20261220.md
(sha256 posted on the Antonina board before any v9 arm). Phases are strictly
ordered: verify cases, run the 21 declared arms with reads only, seal every
output digest, and only then open hidden truth for post hoc canonical
scoring. The assembler never receives truth, labels, seed, molecule count,
cap or gate arguments; variants are separate default-off builds of one source.

The candidate keeps an over-cap (molecule, coordinate) placement as bounded
evidence instead of rejecting it: seed support is bounded by a maximum
matching of molecules against coordinates, at COPY_CAP reads per independent
placement, and the extension gate keeps the existing clamp pairing rule.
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

DENSE_SEEDS = tuple(range(24120, 24132))
DETERMINISM_SEED = 24120
NOUMI_SEED = 24132
NOUMI_PAIRS = 2000
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
MIXTURE_SEED = 24200
MIXTURE_MOLECULES = 100
MIXTURE_LADDER = (800, 80, 40)
MIXTURE_STRATUM = 13
MIXTURE_PAIRS = ((MIXTURE_MOLECULES - MIXTURE_STRATUM * len(MIXTURE_LADDER))
                 + MIXTURE_STRATUM * sum(MIXTURE_LADDER))
COPY_CAP = 64
RELIEF_CAP = 128
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
PREDECLARATION_SHA256 = (
    "ccb9dcf1cd3dc3f5ca7842ce55ef2bcdcfc8e5228d7b69912f9d4818205d38cb")
V8_SUMMARY_SHA256 = (
    "734729617b9abf205209dc1bf3332b67562ed1be9da923afebeadd5cf0520001")
V8_MANIFESTS_SHA256 = (
    "66c8bbdd47e3bdd48f56250f0095fcfee18ec9951df375ce81b1fd8e0dc87d96")
NOUMI_OFF_SHA256 = (
    "398455d01d46c1a68f2dce9116b02ba07334ea8e6608e66628d5294f2d217c68")
TRACE_24126_COPYDIST = {"entries": 20800, "cap": 64, "maxcopies": 99,
                        "over": 18600}
SEALED_BINARIES = {
    "off": "6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854",
    "on64": "ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9",
    "on128": "cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f",
    "trace": "bf40605f328054c25b3bb0544a77e3ad6f0d45ca6c8d6e1b0766be514ccd6d09",
    "clamp": "f8ec30289e301ea217307adb87b712483fbf5ea825b05f9799f136903e80c086",
}
CATASTROPHE_FLOOR = 0.9
MEAN_MARGIN = 0.002
MIXTURE_MARGIN = 0.001
IMPROVEMENT_MARGIN = 0.001


def dense_case_name(seed):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}"


def mixture_case_name():
    return f"pcr_jackpot-mixture-m{MIXTURE_MOLECULES}-s{MIXTURE_SEED}"


def _manifest_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _verify_reads(case):
    manifest = json.loads((case / "manifest.json").read_text())
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return manifest


def ensure_dense_case(data_root, seed):
    case = Path(data_root) / dense_case_name(seed)
    if not (case / "manifest.json").is_file():
        raise ValueError(f"dense case missing; sealed v8 cases must be reused: {case}")
    manifest = _verify_reads(case)
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": "jackpot",
                "seed": seed, "pairs": DENSE_PAIRS,
                "umi_molecule_count": DENSE_MOLECULES}
    for key, value in declared.items():
        if manifest.get(key) != value:
            raise ValueError(f"existing case is not the declared pool: {case}")
    return case


def ensure_mixture_case(data_root):
    case = Path(data_root) / mixture_case_name()
    if (case / "manifest.json").is_file():
        manifest = _verify_reads(case)
        if (manifest.get("synthetic_mode") != PCR_JACKPOT_UMI_MODE
                or manifest.get("umi_pool") != "mixture"
                or manifest.get("seed") != MIXTURE_SEED
                or manifest.get("pairs") != MIXTURE_PAIRS
                or manifest.get("umi_molecule_count") != MIXTURE_MOLECULES):
            raise ValueError(f"existing mixture case is not the declared pool: {case}")
        return case
    clear_partial(case)
    manifest = generate_case(
        data_root, "pcr_jackpot", MIXTURE_SEED, MIXTURE_PAIRS,
        umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="mixture",
        umi_molecules=MIXTURE_MOLECULES)
    _verify_reads(case)
    return case


def declared_arms():
    declared = []
    for seed in DENSE_SEEDS:
        declared.append((f"indep-s{seed}", "indep", "dense", seed))
    declared.append((f"indep-r-s{DETERMINISM_SEED}", "indep", "dense",
                     DETERMINISM_SEED))
    declared.append(("indep-noumi", "indep", "noumi", NOUMI_SEED))
    declared.append(("trace-indep-s24126", "trace_indep", "dense", 24126))
    for arm in ("off", "on64", "on128", "clamp", "indep", "indep-r"):
        declared.append((f"{arm}-mixture", "indep" if arm == "indep-r" else arm,
                         "mixture", MIXTURE_SEED))
    return declared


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


def trace_summary(log_path):
    text = Path(log_path).read_text(errors="replace")
    distributions = [{key: int(value) for key, value in match.groupdict().items()}
                     for match in COPYDIST.finditer(text)]
    return {"copydist": distributions,
            "copydist_count": len(distributions),
            "seedweight_count": sum(line.startswith("SEEDWEIGHT")
                                    for line in text.splitlines())}


def check_v8_context(path):
    if _manifest_digest(path) != V8_SUMMARY_SHA256:
        raise ValueError("sealed v8 summary digest mismatch")
    summary = json.loads(Path(path).read_text())
    per_seed = summary["per_seed"]
    return {seed: {"off": row["off_truth31"], "on64": row["on64_truth31"],
                   "on128": row["on128_truth31"],
                   "maxcopies": row["maxcopies"],
                   "off_sha256": summary["arms"][f"off-s{seed}"]["sha256"]}
            for seed, row in per_seed.items()}


def check_v8_manifests(path, cases):
    """The copied dense/no-UMI cases must match the sealed v8 manifests."""
    if _manifest_digest(path) != V8_MANIFESTS_SHA256:
        raise ValueError("sealed v8 case-manifests digest mismatch")
    sealed = json.loads(Path(path).read_text())
    for key, manifest in sealed.items():
        kind, seed = key.split("-")
        case = cases[(kind, int(seed))]
        local = json.loads((case / "manifest.json").read_text())
        for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
            if (local["sha256"][relative] != manifest["sha256"][relative]
                    or fingerprint(case / relative) != manifest["sha256"][relative]):
                raise ValueError(f"sealed manifest mismatch: {key}/{relative}")


def per_seed_rows(sealed, candidate):
    rows = {}
    for seed in DENSE_SEEDS:
        reference = sealed[str(seed)]
        rows[seed] = {
            "off_truth31": reference["off"],
            "off_sha256": reference["off_sha256"],
            "on64_truth31": reference["on64"],
            "on128_truth31": reference["on128"],
            "maxcopies": reference["maxcopies"],
            "indep_truth31": candidate[seed]["truth31_union_recovery"],
            "indep_sha256": candidate[seed]["sha256"],
            "indep_contigs": candidate[seed]["contig_count"],
            "catastrophic": candidate[seed]["truth31_union_recovery"] < 0.5,
        }
    return rows


def decide(summary):
    """Apply the predeclared V and P gates; returns (verdict, reasons)."""
    if not summary["validity_ok"]:
        return "INVALID", list(summary["validity_failures"])
    reasons = []
    if not summary["catastrophe_free"]:
        reasons.append("P1-catastrophic-seed")
    if summary["mean_indep"] < summary["mean_off"] - MEAN_MARGIN:
        reasons.append("P2-mean-below-off")
    if summary["mixture_indep_truth31"] < summary["mixture_best_cap"] - MIXTURE_MARGIN:
        reasons.append("P3-mixture-below-cap-arm")
    if summary["mixture_indep_sha256"] == summary["mixture_on128_sha256"]:
        reasons.append("P4-equivalent-to-cap-raise")
    if not summary["mechanism_observed"]:
        reasons.append("P5-no-observed-mechanism")
    return ("GO" if not reasons else "NO-GO"), reasons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--v8-summary", type=Path, required=True)
    parser.add_argument("--v8-manifests", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on128-bin", type=Path, required=True)
    parser.add_argument("--trace-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--indep-bin", type=Path, required=True)
    parser.add_argument("--trace-indep-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "on128": args.on128_bin, "trace": args.trace_bin,
                "clamp": args.clamp_bin, "indep": args.indep_bin,
                "trace_indep": args.trace_indep_bin}
    sealed = check_v8_context(args.v8_summary)

    cases = {("dense", seed): ensure_dense_case(args.data_root, seed)
             for seed in DENSE_SEEDS}
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(
        args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    cases[("mixture", MIXTURE_SEED)] = ensure_mixture_case(args.data_root)
    check_v8_manifests(args.v8_manifests, cases)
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

    dense = {seed: scored(f"indep-s{seed}", "dense", seed)
             for seed in DENSE_SEEDS}
    rows = per_seed_rows(sealed, dense)
    mixture = {arm: scored(f"{arm}-mixture", "mixture", MIXTURE_SEED)
               for arm in ("off", "on64", "on128", "clamp", "indep", "indep-r")}
    trace = trace_summary(
        out_dir / "logs" / "trace-indep-s24126" /
        f"{dense_case_name(24126)}.log")

    binary_digests = {name: fingerprint(path)
                      for name, path in binaries.items()}
    validity_failures = []
    if any(binary_digests[name] != digest
           for name, digest in SEALED_BINARIES.items()):
        validity_failures.append("V0-sealed-binary-digest")
    if not all(record["rc"] == 0 for record in records.values()):
        validity_failures.append("V1-arm-exit")
    if (records[f"indep-r-s{DETERMINISM_SEED}"]["sha256"]
            != records[f"indep-s{DETERMINISM_SEED}"]["sha256"]
            or records["indep-r-mixture"]["sha256"]
            != records["indep-mixture"]["sha256"]
            or records[f"indep-s{DETERMINISM_SEED}"]["sha256"] is None):
        validity_failures.append("V2-determinism")
    if records["indep-noumi"]["sha256"] != NOUMI_OFF_SHA256:
        validity_failures.append("V3-no-umi-identity")
    copydist = trace["copydist"][0] if trace["copydist"] else {}
    if (records["trace-indep-s24126"]["sha256"]
            != records["indep-s24126"]["sha256"]
            or trace["copydist_count"] != 1
            or copydist != TRACE_24126_COPYDIST
            or trace["seedweight_count"] < 1):
        validity_failures.append("V4-trace-wiring")
    if not all(row["off_truth31"] >= 0.5 for row in rows.values()):
        validity_failures.append("V5-baseline-degenerate")

    mean_off = mean(row["off_truth31"] for row in rows.values())
    mean_indep = mean(row["indep_truth31"] for row in rows.values())
    mechanism = any(
        row["indep_sha256"] != row["off_sha256"]
        or row["indep_truth31"] > row["off_truth31"] + IMPROVEMENT_MARGIN
        for row in rows.values())
    summary = {
        "schema": "ivanka.independent-support-v9.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "source_base": "84611ffcd90fa224ad65136463558d8efefb45c3",
        "origin_main": "3b80fc66abdc02be672c54390c9fa6666ab7ef5f",
        "copy_cap": COPY_CAP, "relief_cap": RELIEF_CAP,
        "dense_seeds": list(DENSE_SEEDS), "noumi_seed": NOUMI_SEED,
        "mixture_seed": MIXTURE_SEED, "mixture_pairs": MIXTURE_PAIRS,
        "mixture_molecules": MIXTURE_MOLECULES,
        "mixture_ladder": list(MIXTURE_LADDER),
        "binaries": binary_digests,
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in rows.items()},
        "mixture": mixture,
        "trace_24126": trace,
        "mean_off": mean_off, "mean_indep": mean_indep,
        "mean_on64": mean(row["on64_truth31"] for row in rows.values()),
        "mean_on128": mean(row["on128_truth31"] for row in rows.values()),
        "catastrophe_free": all(
            row["indep_truth31"] >= CATASTROPHE_FLOOR for row in rows.values()),
        "mixture_indep_truth31": mixture["indep"]["truth31_union_recovery"],
        "mixture_best_cap": max(mixture["on64"]["truth31_union_recovery"],
                                mixture["on128"]["truth31_union_recovery"]),
        "mixture_indep_sha256": mixture["indep"]["sha256"],
        "mixture_on128_sha256": mixture["on128"]["sha256"],
        "mechanism_observed": mechanism,
        "validity_ok": not validity_failures,
        "validity_failures": validity_failures,
    }
    decision, reasons = decide(summary)
    summary["decision"] = decision
    summary["reasons"] = reasons
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"decision": decision, "reasons": reasons,
                      "mean_off": mean_off, "mean_indep": mean_indep,
                      "catastrophe_free": summary["catastrophe_free"],
                      "mixture_indep": summary["mixture_indep_truth31"],
                      "mixture_best_cap": summary["mixture_best_cap"],
                      "mixture_digest_distinct":
                          summary["mixture_indep_sha256"]
                          != summary["mixture_on128_sha256"],
                      "validity_failures": validity_failures,
                      "per_seed": {str(seed): {
                          key: row[key] for key in
                          ("off_truth31", "on64_truth31", "on128_truth31",
                           "indep_truth31")}
                          for seed, row in rows.items()}},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
