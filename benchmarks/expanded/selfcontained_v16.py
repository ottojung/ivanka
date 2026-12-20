"""Bounded v16 self-contained assigned-denominator confirmation experiment.

The binding design is PREDECLARATION-selfcontained-v16-20261220.md (sha256
45a4ebe5..., posted on the Antonina board at 2026-12-20T21:52:14Z before any v16
case generation or v16 assembler arm). Phases are strictly ordered: generate
and verify the declared cases, run the declared arms with reads only, seal
every output digest, and only then open hidden truth for post hoc canonical
scoring and the burden check.

v15's V7 depended on the sealed v11 24415 off/clamp FASTAs, which are absent.
This experiment makes V7 decidable: the 24415 case is deterministically
regenerated, and the recorded off/clamp scores and the sealed clamp digest are
reconstructed from fresh arms. It also tests whether the assigned-denominator
fix composes with the umi-copy-independent seed weighting.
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
                                      fingerprint, score_output,
                                      seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

DENSE_SEEDS = (24900, 24901, 24902, 24903, 24904, 24905)
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
INDEPENDENT_DENSE_SEED = 24910
INDEPENDENT_WIDE_SEED = 24911
INDEPENDENT_WIDE_MOLECULES = 2000
MIXTURE_SEED = 24920
MIXTURE_MOLECULES = 520
MIXTURE_LADDER = (800, 80, 40)
MIXTURE_STRATUM = 13
MIXTURE_PAIRS = ((MIXTURE_MOLECULES - MIXTURE_STRATUM * len(MIXTURE_LADDER))
                 + MIXTURE_STRATUM * sum(MIXTURE_LADDER))
NOUMI_SEED = 24921
NOUMI_PAIRS = 2000
DIAGNOSTIC_SEED = 24415
DIAGNOSTIC_R1 = "c3f2927764370b979ad3dfe147a05717d54a2344264f0ff38009b1c3eb826858"
DIAGNOSTIC_R2 = "e2429228e8ef6b0fa48c1eb26978b3779650cfb96cd78e92686337603c802cb9"
ARMS = ("off", "clamp", "indep", "retain2", "both")
BASELINE = {"retain2": "clamp", "both": "indep"}
ANCHOR_OFF_T = 0.9962585741010185
ANCHOR_CLAMP_T = 0.817397630430264
ANCHOR_CLAMP_SHA = ("33db19f4891d3f1a7f3c37602291bdced829af5e6fbf0f40cabbe108d9ea7664")
WALL_SECONDS = 900
ADDRESS_SPACE = 4_000_000_000
CPU_SECONDS = 2400
RECOVERY = 0.9
BASELINE_FLOOR = 0.5
FIX_MARGIN = 0.05
REGRESSION_MARGIN = 0.005
CONTROL_MARGIN = 0.01
TRUTH_SUPPORT_FLOOR = 0.5
ANCHOR_TOLERANCE = 1e-5
CONTROLS = ("indep-dense", "indep-wide")


def umi_case_name(pool, molecules, seed):
    if molecules == 13:
        return f"pcr_jackpot-{pool}-s{seed}"
    return f"pcr_jackpot-{pool}-m{molecules}-s{seed}"


def declared_arms():
    arms = [(f"{arm}-s{DIAGNOSTIC_SEED}", arm, "diagnostic", DIAGNOSTIC_SEED)
            for arm in ARMS]
    for seed in DENSE_SEEDS:
        for arm in ARMS:
            arms.append((f"{arm}-s{seed}", arm, "dense", seed))
    for arm in ("retain2", "both"):
        arms.append((f"{arm}-r-s{DENSE_SEEDS[0]}", arm, "dense", DENSE_SEEDS[0]))
    for seed, kind in ((INDEPENDENT_DENSE_SEED, "indep-dense"),
                       (INDEPENDENT_WIDE_SEED, "indep-wide"),
                       (MIXTURE_SEED, "mixture"),
                       (NOUMI_SEED, "noumi")):
        for arm in ARMS:
            arms.append((f"{arm}-{kind}", arm, kind, seed))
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


def diagnostic_case(data_root):
    case = ensure_umi_case(data_root, DIAGNOSTIC_SEED, "jackpot",
                           DENSE_MOLECULES, DENSE_PAIRS)
    manifest = _verify_reads(case)
    if (manifest["sha256"]["reads/R1.fastq.gz"] != DIAGNOSTIC_R1
            or manifest["sha256"]["reads/R2.fastq.gz"] != DIAGNOSTIC_R2):
        raise ValueError("diagnostic 24415 reads do not match the sealed v11 manifest")
    return case


def _t(row):
    return row["truth31_union_recovery"]


def go_rule(per_seed, controls, mixture, diagnostic, burden):
    def no_dense_regression(fixed, baseline):
        return all(
            _t(per_seed[seed][fixed]) >= _t(per_seed[seed][baseline]) - REGRESSION_MARGIN
            and (_t(per_seed[seed][baseline]) < RECOVERY
                 or _t(per_seed[seed][fixed]) >= RECOVERY)
            for seed in DENSE_SEEDS)

    def controls_hold(fixed, baseline):
        return all(
            _t(controls[name][fixed]) >= RECOVERY
            and _t(controls[name][fixed]) >= _t(controls[name][baseline]) - CONTROL_MARGIN
            for name in CONTROLS)

    def recovery(fixed, baseline):
        return (_t(diagnostic[fixed]) >= RECOVERY
                and _t(diagnostic[fixed]) >= _t(diagnostic[baseline]) + FIX_MARGIN)

    a = {
        "A1-diagnostic-recovery": recovery("retain2", "clamp"),
        "A2-no-dense-regression": no_dense_regression("retain2", "clamp"),
        "A3-positive-controls": controls_hold("retain2", "clamp"),
        "A4-mixture": _t(mixture["retain2"]) >= _t(mixture["off"]) - REGRESSION_MARGIN,
        "A5-bounded-honest-burden": (burden["retain2"]["at_most_one_extra"]
                                    and burden["retain2"]["added_truth_supported"]),
    }
    b = {
        "B1-diagnostic-recovery": recovery("both", "indep"),
        "B2-no-dense-regression": no_dense_regression("both", "indep"),
        "B3-positive-controls": controls_hold("both", "indep"),
        "B4-mixture": _t(mixture["both"]) >= _t(mixture["off"]) - REGRESSION_MARGIN,
        "B5-bounded-honest-burden": (burden["both"]["at_most_one_extra"]
                                    and burden["both"]["added_truth_supported"]),
    }
    go_a, go_b = all(a.values()), all(b.values())
    return {"a": a, "b": b, "go_a": go_a, "go_b": go_b, "go": go_a and go_b}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--clamp-bin", type=Path, required=True)
    parser.add_argument("--indep-bin", type=Path, required=True)
    parser.add_argument("--retain2-bin", type=Path, required=True)
    parser.add_argument("--both-bin", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"off": args.off_bin, "clamp": args.clamp_bin,
                "indep": args.indep_bin, "retain2": args.retain2_bin,
                "both": args.both_bin}

    cases = {("dense", seed): ensure_umi_case(
        args.data_root, seed, "jackpot", DENSE_MOLECULES, DENSE_PAIRS)
        for seed in DENSE_SEEDS}
    cases[("indep-dense", INDEPENDENT_DENSE_SEED)] = ensure_umi_case(
        args.data_root, INDEPENDENT_DENSE_SEED, "independent",
        DENSE_MOLECULES, DENSE_PAIRS)
    cases[("indep-wide", INDEPENDENT_WIDE_SEED)] = ensure_umi_case(
        args.data_root, INDEPENDENT_WIDE_SEED, "independent",
        INDEPENDENT_WIDE_MOLECULES, DENSE_PAIRS)
    cases[("mixture", MIXTURE_SEED)] = ensure_umi_case(
        args.data_root, MIXTURE_SEED, "mixture", MIXTURE_MOLECULES, MIXTURE_PAIRS)
    cases[("noumi", NOUMI_SEED)] = ensure_noumi_case(
        args.data_root, NOUMI_SEED, NOUMI_PAIRS)
    cases[("diagnostic", DIAGNOSTIC_SEED)] = diagnostic_case(args.data_root)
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
                       for arm in ARMS}
                for seed in DENSE_SEEDS}
    controls = {}
    for name, seed in (("indep-dense", INDEPENDENT_DENSE_SEED),
                       ("indep-wide", INDEPENDENT_WIDE_SEED)):
        controls[name] = {arm: scored(f"{arm}-{name}", name, seed) for arm in ARMS}
    mixture = {arm: scored(f"{arm}-mixture", "mixture", MIXTURE_SEED)
               for arm in ARMS}
    diagnostic = {arm: scored(f"{arm}-s{DIAGNOSTIC_SEED}", "diagnostic",
                              DIAGNOSTIC_SEED) for arm in ARMS}

    burden = {arm: {"at_most_one_extra": True, "added_truth_supported": True,
                    "added": {}} for arm in BASELINE}
    prefix_failures = []
    for label, arm, kind, seed in declared_arms():
        if arm not in BASELINE or "-r-s" in label:
            continue
        baseline = BASELINE[arm]
        base_label = f"{baseline}-" + label.split("-", 1)[1]
        if records[label]["rc"] != 0 or records[base_label]["rc"] != 0:
            continue
        base_digests = contig_digests(output(base_label))
        fixed_digests = contig_digests(output(label))
        if fixed_digests[:len(base_digests)] != base_digests:
            prefix_failures.append(label)
        if len(fixed_digests) > len(base_digests) + 1:
            burden[arm]["at_most_one_extra"] = False
        if len(fixed_digests) > len(base_digests):
            kmers = truth_kmers(cases[(kind, seed)])
            added = read_fasta(output(label))[len(base_digests):]
            burden[arm]["added"][label] = [
                {"len": len(seq), "truth_support": truth_support(seq, kmers)}
                for _, seq in added]
            if any(entry["truth_support"] < TRUTH_SUPPORT_FLOOR
                   for entry in burden[arm]["added"][label]):
                burden[arm]["added_truth_supported"] = False

    clamp_24415 = read_fasta(output("clamp-s24415"))
    indep_24415 = read_fasta(output("indep-s24415"))
    if len(clamp_24415) != 1 or len(indep_24415) != 1:
        prefix_failures.append("24415-baseline-contig-count")
    else:
        clamp_digest = contig_digests(output("clamp-s24415"))[0]
        indep_digest = contig_digests(output("indep-s24415"))[0]
        for fixed, baseline_digest in (("retain2", clamp_digest),
                                       ("both", indep_digest)):
            digests = contig_digests(output(f"{fixed}-s24415"))
            if not digests or digests[0] != baseline_digest:
                prefix_failures.append(f"{fixed}-s24415-first-contig")

    v7 = {
        "off_T": _t(diagnostic["off"]),
        "off_expected": ANCHOR_OFF_T,
        "off_ok": abs(_t(diagnostic["off"]) - ANCHOR_OFF_T) <= ANCHOR_TOLERANCE,
        "clamp_T": _t(diagnostic["clamp"]),
        "clamp_expected": ANCHOR_CLAMP_T,
        "clamp_ok": abs(_t(diagnostic["clamp"]) - ANCHOR_CLAMP_T) <= ANCHOR_TOLERANCE,
        "clamp_sha256": records["clamp-s24415"]["sha256"],
        "clamp_sha_expected": ANCHOR_CLAMP_SHA,
        "clamp_sha_ok": records["clamp-s24415"]["sha256"] == ANCHOR_CLAMP_SHA,
    }
    v7["ok"] = v7["off_ok"] and v7["clamp_ok"] and v7["clamp_sha_ok"]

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
    if records[f"retain2-r-s{DENSE_SEEDS[0]}"]["sha256"] != records[f"retain2-s{DENSE_SEEDS[0]}"]["sha256"] \
            or records[f"both-r-s{DENSE_SEEDS[0]}"]["sha256"] != records[f"both-s{DENSE_SEEDS[0]}"]["sha256"]:
        validity_failures.append("V2-determinism")
    if not (noumi[0] is not None and len(set(noumi)) == 1):
        validity_failures.append("V3-no-umi-identity")
    if (any(_t(per_seed[seed]["off"]) < BASELINE_FLOOR for seed in DENSE_SEEDS)
            or _t(mixture["off"]) < BASELINE_FLOOR
            or any(_t(controls[name]["clamp"]) < BASELINE_FLOOR for name in CONTROLS)):
        validity_failures.append("V4-informative-baselines")
    if prefix_failures:
        validity_failures.append("V6-retain-wiring")
    if not v7["ok"]:
        validity_failures.append("V7-sealed-rescore")
    conditions = go_rule(per_seed, controls, mixture, diagnostic, burden)
    decision = ("INVALID" if validity_failures else "GO" if conditions["go"] else "NO-GO")
    summary = {
        "schema": "ivanka.selfcontained-v16.summary.v1",
        "source_base": "6c6d18aa",
        "origin_main": "fae51c77fcc41c790caac21f857fcb9a45571710",
        "dense_seeds": list(DENSE_SEEDS),
        "binaries": {name: fingerprint(path) for name, path in binaries.items()},
        "arms": dict(sorted(records.items())),
        "per_seed": {str(seed): row for seed, row in per_seed.items()},
        "controls": controls,
        "mixture": mixture,
        "diagnostic": diagnostic,
        "v7": v7,
        "burden": burden,
        "prefix_failures": prefix_failures,
        "means": {arm: mean(_t(per_seed[seed][arm]) for seed in DENSE_SEEDS)
                  for arm in ARMS},
        "conditions": conditions,
        "validity_ok": not validity_failures,
        "validity_failures": validity_failures,
        "decision": decision,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "decision": decision,
        "go_a": conditions["go_a"],
        "go_b": conditions["go_b"],
        "conditions_a": conditions["a"],
        "conditions_b": conditions["b"],
        "validity_failures": validity_failures,
        "v7": v7,
        "means": summary["means"],
        "diagnostic_T": {arm: _t(diagnostic[arm]) for arm in ARMS},
        "burden": burden,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
