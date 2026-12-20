"""Bounded v11 corrected replication of the v9 dense-jackpot recovery.

The binding design is PREDECLARATION-copy-attribution-v11-20261220.md
(sha256 posted on the Antonina board before any v11 case generation or v11
assembler arm). Phases are strictly ordered: generate and verify the declared
cases, run the declared arms with reads only, seal every output digest, and
only then open hidden truth for post hoc canonical scoring. The assembler
never receives truth, labels, seed, molecule count, cap or gate arguments;
variants are separate default-off builds of one source.

The v9 candidate changed two things at once: seed support became a bounded
maximum matching of molecules against coordinates, and both UMI admissibility
gates clamped over-cap placements instead of rejecting them. This experiment
crosses the two changes: `seed` enables only the matching seed weighting,
`ext` enables only the extension clamp, `indep` enables both (the v9
candidate) and `clamp` enables the seed clamp plus the extension clamp.

v11 corrects the v10 no-UMI control (mutual identity on the fresh case, never
a cross-case sealed digest) and adds the all-seed necessity rule so a
seed-arm regression on a non-catastrophic seed is not ignored. Feature
semantics, case regime, arms and scoring are unchanged from v10.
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

DENSE_SEEDS = tuple(range(24400, 24418))
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
NOUMI_SEED = 24451
NOUMI_PAIRS = 2000
MIXTURE_SEED = 24450
MIXTURE_MOLECULES = 520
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
    "34d0515b8d23f31b38a15debd4fdcd27e4bf31c8000852a647cc1897ae93c9fd")
# Reference arms are built from pristine 84611ff and must reproduce the
# sealed v7/v8/v9/v10 digests.
SEALED_BINARIES = {
    "off": "6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854",
    "on64": "ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9",
    "on128": "cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f",
    "clamp": "f8ec30289e301ea217307adb87b712483fbf5ea825b05f9799f136903e80c086",
}
CATASTROPHE = 0.5
RECOVERY = 0.9
BASELINE_FLOOR = 0.5
MIXTURE_CAP_EFFECT = 0.005
DENSE_ARMS = ("off", "on64", "on128", "clamp", "indep", "seed", "ext")
MIXTURE_ARMS = ("off", "on64", "on128", "clamp", "indep", "seed", "ext")


def dense_case_name(seed):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}"


def mixture_case_name():
    return f"pcr_jackpot-mixture-m{MIXTURE_MOLECULES}-s{MIXTURE_SEED}"


def declared_arms():
    declared = []
    for seed in DENSE_SEEDS:
        for arm in DENSE_ARMS:
            declared.append((f"{arm}-s{seed}", arm, "dense", seed))
    first = DENSE_SEEDS[0]
    declared.append((f"ext-r-s{first}", "ext", "dense", first))
    declared.append((f"trace-seed-s{first}", "trace_seed", "dense", first))
    declared.append((f"trace-ext-s{first}", "trace_ext", "dense", first))
    declared.append(("off-noumi", "off", "noumi", NOUMI_SEED))
    declared.append(("seed-noumi", "seed", "noumi", NOUMI_SEED))
    declared.append(("ext-noumi", "ext", "noumi", NOUMI_SEED))
    for arm in MIXTURE_ARMS + ("ext-r",):
        declared.append((f"{arm}-mixture", "ext" if arm == "ext-r" else arm,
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
DECISION = re.compile(r"^(?P<kind>SEEDDEC|EXTDEC) .*reason=(?P<reason>[a-z-]+)")


def trace_summary(log_path):
    text = Path(log_path).read_text(errors="replace")
    distributions = [{key: int(value) for key, value in match.groupdict().items()}
                     for match in COPYDIST.finditer(text)]
    reasons = {}
    for line in text.splitlines():
        match = DECISION.match(line)
        if match:
            key = f"{match.group('kind')}-{match.group('reason')}"
            reasons[key] = reasons.get(key, 0) + 1
    return {"copydist": distributions,
            "copydist_count": len(distributions),
            "seedweight_count": sum(line.startswith("SEEDWEIGHT")
                                    for line in text.splitlines()),
            "reasons": reasons}


def _verify_reads(case):
    manifest = json.loads((case / "manifest.json").read_text())
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return manifest


def ensure_dense_case(data_root, seed):
    case = Path(data_root) / dense_case_name(seed)
    if not (case / "manifest.json").is_file():
        clear_partial(case)
        generate_case(data_root, "pcr_jackpot", seed, DENSE_PAIRS,
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
                      umi_molecules=DENSE_MOLECULES)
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
    if not (case / "manifest.json").is_file():
        clear_partial(case)
        generate_case(data_root, "pcr_jackpot", MIXTURE_SEED, MIXTURE_PAIRS,
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="mixture",
                      umi_molecules=MIXTURE_MOLECULES)
    manifest = _verify_reads(case)
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": "mixture",
                "seed": MIXTURE_SEED, "pairs": MIXTURE_PAIRS,
                "umi_molecule_count": MIXTURE_MOLECULES}
    for key, value in declared.items():
        if manifest.get(key) != value:
            raise ValueError(f"existing case is not the declared pool: {case}")
    return case


def _t(row):
    return row["truth31_union_recovery"]


def classify_dense(per_seed):
    """Per-seed attribution class on the predeclared cap-64 catastrophes."""
    catastrophic = [seed for seed in DENSE_SEEDS if _t(per_seed[seed]["on64"]) < CATASTROPHE]
    classes = {}
    for seed in catastrophic:
        seed_ok = _t(per_seed[seed]["seed"]) >= RECOVERY
        ext_ok = _t(per_seed[seed]["ext"]) >= RECOVERY
        if seed_ok and ext_ok:
            classes[seed] = "BOTH"
        elif seed_ok:
            classes[seed] = "SEED"
        elif ext_ok:
            classes[seed] = "EXT"
        else:
            classes[seed] = "NEITHER"
    return catastrophic, classes


def attribute_catastrophe(classes):
    """Rule C: dense attribution from the fixed per-seed catastrophe classes."""
    if not classes:
        return "NO-CATASTROPHE", {}
    values = list(classes.values())
    counts = {name: values.count(name)
              for name in ("SEED", "EXT", "BOTH", "NEITHER")}
    if counts["NEITHER"]:
        verdict = "INTERACTION-OR-UNEXPLAINED"
    elif set(values) == {"BOTH"}:
        verdict = "BOTH-SUFFICIENT"
    elif set(values) <= {"EXT", "BOTH"}:
        verdict = "EXTENSION-CLAMP"
    elif set(values) <= {"SEED", "BOTH"}:
        verdict = "SEED-WEIGHTING"
    else:
        verdict = "MIXED"
    return verdict, counts


def regressions(per_seed):
    """Candidate-safe seeds where one single change loses the 0.9 floor."""
    seed_regressions = []
    ext_regressions = []
    for seed in DENSE_SEEDS:
        row = per_seed[seed]
        if _t(row["indep"]) < RECOVERY:
            continue
        if _t(row["seed"]) < RECOVERY:
            seed_regressions.append(seed)
        if _t(row["ext"]) < RECOVERY:
            ext_regressions.append(seed)
    return seed_regressions, ext_regressions


def necessity_verdict(seed_regressions, ext_regressions):
    """Rule N: which single change is necessary on candidate-safe seeds."""
    if seed_regressions and ext_regressions:
        return "BOTH-NECESSARY-INTERACTION"
    if seed_regressions:
        return "EXTENSION-CLAMP"
    if ext_regressions:
        return "SEED-WEIGHTING"
    return "NO-NECESSITY-SIGNAL"


def mixture_gates(mixture):
    gates = {
        "M0-baseline-informative": (
            mixture["off"]["contig_count"] >= 1
            and _t(mixture["off"]) >= BASELINE_FLOOR),
        "M1-cap128-binds": (
            mixture["on128"]["sha256"] != mixture["off"]["sha256"]),
        "M2-cap64-harms": (
            _t(mixture["on64"]) < _t(mixture["off"]) - MIXTURE_CAP_EFFECT),
        "M3-not-a-cap-raise": (
            mixture["clamp"]["sha256"] != mixture["on128"]["sha256"]
            and mixture["indep"]["sha256"] != mixture["on128"]["sha256"]),
    }
    return gates


def mixture_verdict(mixture, gates):
    if not gates["M0-baseline-informative"]:
        return "MIXTURE-INVALID-DEGENERATE-BASELINE"
    if not gates["M1-cap128-binds"]:
        return "MIXTURE-CAP128-NEUTRAL"
    if not gates["M2-cap64-harms"]:
        return "MIXTURE-CAP64-NEUTRAL"
    if not gates["M3-not-a-cap-raise"]:
        return "MIXTURE-CAP-RAISE-EQUIVALENT"
    seed_ok = _t(mixture["seed"]) >= RECOVERY
    ext_ok = _t(mixture["ext"]) >= RECOVERY
    if seed_ok and ext_ok:
        return "MIXTURE-BOTH"
    if seed_ok:
        return "MIXTURE-SEED"
    if ext_ok:
        return "MIXTURE-EXT"
    return "MIXTURE-NEITHER"


def decide(summary):
    """Apply the predeclared V gates, necessity rule N and catastrophe rule C."""
    if not summary["validity_ok"]:
        return "INVALID", list(summary["validity_failures"])
    summary["mixture_verdict"] = mixture_verdict(summary["mixture"],
                                                summary["mixture_gates"])
    per_seed = {int(seed): row for seed, row in summary["per_seed"].items()}
    if any(_t(per_seed[seed]["indep"]) < RECOVERY for seed in DENSE_SEEDS):
        return "CANDIDATE-FAILS-NO-ATTRIBUTION", []
    seed_regressions, ext_regressions = regressions(per_seed)
    summary["seed_regressions"] = seed_regressions
    summary["ext_regressions"] = ext_regressions
    necessity = necessity_verdict(seed_regressions, ext_regressions)
    summary["necessity_verdict"] = necessity
    if necessity == "EXTENSION-CLAMP":
        return "EXTENSION-CLAMP", []
    if necessity == "SEED-WEIGHTING":
        return "SEED-WEIGHTING", []
    if necessity == "BOTH-NECESSARY-INTERACTION":
        return "INTERACTION-OR-UNEXPLAINED", []
    catastrophe, counts = attribute_catastrophe(summary["classes"])
    summary["attribution"] = catastrophe
    summary["class_counts"] = counts
    if catastrophe == "NO-CATASTROPHE":
        return "INCONCLUSIVE-NO-CATASTROPHE", []
    return catastrophe, []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on64-bin", type=Path, required=True)
    parser.add_argument("--on128-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--indep-bin", type=Path, required=True)
    parser.add_argument("--seed-bin", type=Path, required=True)
    parser.add_argument("--ext-bin", type=Path, required=True)
    parser.add_argument("--trace-seed-bin", type=Path, required=True)
    parser.add_argument("--trace-ext-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "on64": args.on64_bin,
                "on128": args.on128_bin, "clamp": args.clamp_bin,
                "indep": args.indep_bin, "seed": args.seed_bin,
                "ext": args.ext_bin, "trace_seed": args.trace_seed_bin,
                "trace_ext": args.trace_ext_bin}

    cases = {("dense", seed): ensure_dense_case(args.data_root, seed)
             for seed in DENSE_SEEDS}
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(
        args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    cases[("mixture", MIXTURE_SEED)] = ensure_mixture_case(args.data_root)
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
                       for arm in DENSE_ARMS}
                for seed in DENSE_SEEDS}
    mixture = {arm: scored(f"{arm}-mixture", "mixture", MIXTURE_SEED)
               for arm in MIXTURE_ARMS}
    trace_seed = trace_summary(
        out_dir / "logs" / f"trace-seed-s{DENSE_SEEDS[0]}" /
        f"{dense_case_name(DENSE_SEEDS[0])}.log")
    trace_ext = trace_summary(
        out_dir / "logs" / f"trace-ext-s{DENSE_SEEDS[0]}" /
        f"{dense_case_name(DENSE_SEEDS[0])}.log")

    binary_digests = {name: fingerprint(path)
                      for name, path in binaries.items()}
    validity_failures = []
    if any(binary_digests[name] != digest
           for name, digest in SEALED_BINARIES.items()):
        validity_failures.append("V0-sealed-binary-digest")
    if not all(record["rc"] == 0 for record in records.values()):
        validity_failures.append("V1-arm-exit")
    first = DENSE_SEEDS[0]
    if (records[f"ext-r-s{first}"]["sha256"]
            != records[f"ext-s{first}"]["sha256"]
            or records[f"ext-s{first}"]["sha256"] is None):
        validity_failures.append("V2-determinism")
    noumi = [records["off-noumi"]["sha256"],
             records["seed-noumi"]["sha256"],
             records["ext-noumi"]["sha256"]]
    if not (noumi[0] is not None and noumi[0] == noumi[1] == noumi[2]):
        validity_failures.append("V3-no-umi-identity")
    if (records[f"trace-seed-s{first}"]["sha256"]
            != records[f"seed-s{first}"]["sha256"]
            or trace_seed["copydist_count"] != 1
            or trace_seed["seedweight_count"] < 1
            or trace_seed["reasons"].get("SEEDDEC-cap", 0) != 0):
        validity_failures.append("V4-trace-seed-wiring")
    if (records[f"trace-ext-s{first}"]["sha256"]
            != records[f"ext-s{first}"]["sha256"]
            or trace_ext["copydist_count"] != 1
            or trace_ext["reasons"].get("SEEDDEC-cap", 0) < 1):
        validity_failures.append("V5-trace-ext-wiring")
    if any(_t(per_seed[seed]["off"]) < BASELINE_FLOOR for seed in DENSE_SEEDS):
        validity_failures.append("V6-dense-baseline-degenerate")
    if any(records[label]["rc"] != 0 for label in records) or len(records) != len(declared_arms()):
        validity_failures.append("V7-record-completeness")

    catastrophic, classes = classify_dense(per_seed)
    summary = {
        "schema": "ivanka.copy-attribution-v11.summary.v1",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "source_base": "d78c66054c388de32b2bcc5df90b2c61771463f6",
        "origin_main": "e2ec75953e5a95808bffde2489cd957e32deca5b",
        "copy_cap": COPY_CAP, "relief_cap": RELIEF_CAP,
        "dense_seeds": list(DENSE_SEEDS), "noumi_seed": NOUMI_SEED,
        "mixture_seed": MIXTURE_SEED, "mixture_pairs": MIXTURE_PAIRS,
        "mixture_molecules": MIXTURE_MOLECULES,
        "mixture_ladder": list(MIXTURE_LADDER),
        "binaries": binary_digests,
        "noumi_sha256": noumi[0],
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): rows for seed, rows in per_seed.items()},
        "catastrophic_seeds": catastrophic,
        "classes": {str(seed): name for seed, name in classes.items()},
        "means": {arm: mean(_t(per_seed[seed][arm]) for seed in DENSE_SEEDS)
                  for arm in DENSE_ARMS},
        "mixture": {arm: row for arm, row in mixture.items()},
        "mixture_gates": mixture_gates(mixture),
        "trace_seed": trace_seed,
        "trace_ext": trace_ext,
        "validity_ok": not validity_failures,
        "validity_failures": validity_failures,
    }
    decision, reasons = decide(summary)
    summary["decision"] = decision
    summary["reasons"] = reasons
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "decision": decision, "reasons": reasons,
        "necessity_verdict": summary.get("necessity_verdict"),
        "seed_regressions": summary.get("seed_regressions"),
        "ext_regressions": summary.get("ext_regressions"),
        "attribution": summary.get("attribution"),
        "class_counts": summary.get("class_counts"),
        "mixture_verdict": summary.get("mixture_verdict"),
        "mixture_gates": summary["mixture_gates"],
        "catastrophic_seeds": catastrophic,
        "means": summary["means"],
        "noumi_sha256": summary["noumi_sha256"],
        "validity_failures": validity_failures,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
