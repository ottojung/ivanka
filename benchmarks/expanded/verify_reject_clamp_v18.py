"""Independent verifier for the v18 reject-versus-clamp evidence.

This verifier does NOT import the v18 runner. It re-reads the declared arms,
the sealed outputs, the case manifests and the summary, re-scores every FASTA
with the unchanged canonical scorer, re-derives the per-seed observables and
the binding decision from the predeclaration text, and checks the diagnostic
reuse against the v17 seal. Any disagreement is a problem.

Usage:
  PYTHONPATH=.:benchmarks python -m benchmarks.expanded.verify_reject_clamp_v18 \
      --root /tmp/opencode/6Mdm95-x0Ksvf-reject-clamp-v18-20261221 \
      --v17-root /tmp/opencode/Pcy67QW-x0Ksvf-multiseed-rep-20261221
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

from .pcr_jackpot_umi_molecule import score_output

DENSE_SEEDS = tuple(range(25100, 25148))
NOUMI_SEED = 25148
REPEAT_SEED = 25100
DIAGNOSTIC_SEEDS = (25011, 25016, 25027)
TRACECLAMP_SEED = 25011
DENSE_PAIRS = 40000
DENSE_MOLECULES = 520
NOUMI_PAIRS = 2000
PRIMARY_CAP = 64
MIN_BINDING_SEEDS = 40
NONINFERIORITY = -0.005
PREDECLARATION_SHA256 = (
    "67339203cc0c5e1a76877dac777af35817cbbb6925f6e4e66d659d29f1601a21")
EXPECTED_BINARIES = {
    "off": "6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854",
    "on64": "ada1260455317da412e11b31aa6b8b9f30bb42484f2d4e81054626106f3967b9",
    "on128": "cb335bc8d50d99c33069acd31057b724aaf90a25ce3c8cfadc79b0750c0c814f",
    "trace": "bf40605f328054c25b3bb0544a77e3ad6f0d45ca6c8d6e1b0766be514ccd6d09",
}
COPYDIST = re.compile(
    r"^COPYDIST entries=(?P<entries>\d+) cap=(?P<cap>\d+) "
    r"maxcopies=(?P<maxcopies>\d+) over=(?P<over>\d+)", re.MULTILINE)
REASON = re.compile(r"reason=(?P<reason>[\w-]+)")
ENTRIES = re.compile(r"entries=(?P<entries>\d+)")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def case_name(seed):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed}"


def declared_arms():
    declared = []
    for seed in DENSE_SEEDS:
        for arm in ("off", "on64", "clamp", "on128", "trace"):
            declared.append((f"{arm}-s{seed}", arm, "dense", seed))
    for arm in ("on64", "clamp"):
        declared.append((f"{arm}-r-s{REPEAT_SEED}", arm, "dense", REPEAT_SEED))
    for arm in ("off", "on64", "clamp"):
        declared.append((f"{arm}-noumi", arm, "noumi", NOUMI_SEED))
    for seed in DIAGNOSTIC_SEEDS:
        declared.append((f"clamp-d-s{seed}", "clamp", "diagnostic", seed))
    declared.append((f"traceclamp-d-s{TRACECLAMP_SEED}", "traceclamp",
                     "diagnostic", TRACECLAMP_SEED))
    return declared


def trace_summary(path):
    text = Path(path).read_text(errors="replace")
    distributions = [m.groupdict() for m in COPYDIST.finditer(text)]
    reasons, cap_with_entries = {}, 0
    for line in text.splitlines():
        if not line.startswith(("SEEDDEC", "EXTDEC")):
            continue
        match = REASON.search(line)
        if not match:
            continue
        reason = match.group("reason")
        reasons[reason] = reasons.get(reason, 0) + 1
        entries = ENTRIES.search(line)
        if (reason == "cap" and entries
                and int(entries.group("entries")) >= 1):
            cap_with_entries += 1
    return {"copydist": [{k: int(v) for k, v in row.items()}
                         for row in distributions],
            "copydist_count": len(distributions),
            "reason_counts": reasons, "cap_with_entries": cap_with_entries}


def decide(e, h, g, mean_dt, binding, validity):
    if validity:
        return "INVALID"
    if binding < MIN_BINDING_SEEDS:
        return "INCONCLUSIVE-REGIME"
    if e == 0:
        return "INCONCLUSIVE-NO-EMPTY"
    if h == e and g == 0 and mean_dt >= NONINFERIORITY:
        return "REJECTION-CAUSES-EMPTY"
    if h == e:
        return "REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR"
    if h > 0:
        return "PARTIAL-REJECTION-CONTRIBUTES"
    return "EMPTINESS-NOT-ATTRIBUTABLE-TO-REJECTION"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--v17-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    repo, data = root / "ivanka", root / "data"
    evd, out = root / "evidence", root / "evidence" / "out"
    problems = []

    def check(condition, message):
        if not condition:
            problems.append(message)

    check(digest(repo / "benchmarks" / "expanded"
                 / "PREDECLARATION-reject-clamp-v18-20261221.md")
          == PREDECLARATION_SHA256, "predeclaration digest")

    records = {}
    for line in (out / "runs.jsonl").read_text().splitlines():
        row = json.loads(line)
        check(row["label"] not in records, f"duplicate record {row['label']}")
        records[row["label"]] = row
    declared = {label: (arm, kind, seed)
                for label, arm, kind, seed in declared_arms()}
    check(set(records) == set(declared),
          f"arm set mismatch missing={sorted(set(declared)-set(records))} "
          f"extra={sorted(set(records)-set(declared))}")

    seal = {}
    for line in (out / "SEAL.sha256").read_text().splitlines():
        sha, relative = line.split("  ", 1)
        seal[relative] = sha
    check(len(seal) == len(declared), f"seal entries {len(seal)}")
    check(len(seal) == len(set(seal)), "seal duplicate entries")

    for label, (arm, kind, seed) in declared.items():
        if label not in records:
            continue
        row, record = records[label], records[label]["record"]
        check(record["rc"] == 0, f"{label} rc {record['rc']}")
        log = out / "logs" / label / f"{row['case']}.log"
        output = out / label / f"{row['case']}.fasta"
        check(log.is_file(), f"{label} missing log")
        check(output.is_file(), f"{label} missing output")
        if log.is_file():
            check(digest(log) == record["stderr_sha256"],
                  f"{label} stderr digest")
        if output.is_file():
            check(digest(output) == record["sha256"], f"{label} output digest")
            relative = f"{label}/{row['case']}.fasta"
            check(seal.get(relative) == record["sha256"],
                  f"{label} seal entry")

    # V7: every declared case manifest is the declared pool and both read
    # digests match the manifest, for the fresh and the reused cases.
    manifests = json.loads((out / "case-manifests.json").read_text())
    for key, manifest in manifests.items():
        kind, seed = key.split("-")
        seed = int(seed)
        if kind == "noumi":
            expected = {"seed": seed, "pairs": NOUMI_PAIRS}
        else:
            expected = {"seed": seed, "pairs": DENSE_PAIRS,
                        "umi_molecule_count": DENSE_MOLECULES}
        for field, value in expected.items():
            check(manifest.get(field) == value, f"V7 manifest {key} {field}")
        case = data / (f"pcr_jackpot-s{seed:03d}" if kind == "noumi"
                       else case_name(seed))
        for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
            check(digest(case / relative) == manifest["sha256"][relative],
                  f"V7 read digest {key} {relative}")

    summary = json.loads((out / "summary.json").read_text())
    check(summary["predeclaration_sha256"] == PREDECLARATION_SHA256,
          "summary predeclaration digest")
    for name, expected in EXPECTED_BINARIES.items():
        check(digest(evd / "bin" / f"ivanka-{name}") == expected,
              f"V0 binary {name}")
        check(summary["binaries"][name]["sha256"] == expected,
              f"summary binary {name}")

    # Independent re-scoring of every dense arm.
    rows = {}
    for seed in DENSE_SEEDS:
        scores = {}
        case = data / case_name(seed)
        for arm in ("off", "on64", "clamp", "on128", "trace"):
            label = f"{arm}-s{seed}"
            scores[arm] = score_output(case, out / label / f"{case.name}.fasta")
        info = trace_summary(out / "logs" / f"trace-s{seed}" / f"{case.name}.log")
        check(info["copydist_count"] == 1, f"V5 copydist count s{seed}")
        row = summary["per_seed"][str(seed)]
        copydist = info["copydist"][0]
        empty = scores["on64"]["contig_count"] == 0
        on128_sha = records[f"on128-s{seed}"]["record"]["sha256"]
        on64_sha = records[f"on64-s{seed}"]["record"]["sha256"]
        binding = (copydist["maxcopies"] > PRIMARY_CAP
                   or copydist["over"] > 0
                   or info["reason_counts"].get("cap", 0) > 0
                   or on128_sha != on64_sha)
        check(row["binding"] == binding, f"binding s{seed}")
        check(row["empty"] == empty, f"empty s{seed}")
        check(abs(row["off_truth31"] - scores["off"]["truth31_union_recovery"]) <= 1e-12,
              f"off T s{seed}")
        check(abs(row["on64_truth31"] - scores["on64"]["truth31_union_recovery"]) <= 1e-12,
              f"on64 T s{seed}")
        check(abs(row["clamp_truth31"] - scores["clamp"]["truth31_union_recovery"]) <= 1e-12,
              f"clamp T s{seed}")
        check(abs(row["on128_truth31"] - scores["on128"]["truth31_union_recovery"]) <= 1e-12,
              f"on128 T s{seed}")
        check(row["informative"] == (
            scores["off"]["contig_count"] >= 1
            and scores["off"]["truth31_union_recovery"] >= 0.5),
            f"informative s{seed}")
        rows[seed] = {
            "empty": empty,
            "clamp_restores": (scores["clamp"]["contig_count"] >= 1
                               and scores["clamp"]["truth31_union_recovery"] >= 0.5),
            "clamp_nonempty_not_restored": (
                scores["clamp"]["contig_count"] >= 1
                and scores["clamp"]["truth31_union_recovery"] < 0.5),
            "clamp_still_empty": scores["clamp"]["contig_count"] == 0,
            "clamp_new_catastrophe": (
                not empty
                and scores["on64"]["truth31_union_recovery"] >= 0.5
                and scores["clamp"]["truth31_union_recovery"] < 0.5),
            "delta": (scores["clamp"]["truth31_union_recovery"]
                      - scores["on64"]["truth31_union_recovery"]),
        }

    empty = [s for s in DENSE_SEEDS if rows[s]["empty"]]
    nonempty = [s for s in DENSE_SEEDS if not rows[s]["empty"]]
    e = len(empty)
    h = sum(rows[s]["clamp_restores"] for s in empty)
    q = sum(rows[s]["clamp_still_empty"] for s in empty)
    nn = sum(rows[s]["clamp_nonempty_not_restored"] for s in empty)
    g = sum(rows[s]["clamp_new_catastrophe"] for s in DENSE_SEEDS)
    mean_dt = (sum(rows[s]["delta"] for s in nonempty) / len(nonempty)
               if nonempty else 0.0)
    binding = sum(summary["per_seed"][str(s)]["binding"] for s in DENSE_SEEDS)
    check(h + q + nn == e, "partition h+q+nn=e")
    for key, value in (("empty_count", e), ("binding_seeds", binding),
                       ("clamp_restored_count", h),
                       ("clamp_still_empty_count", q),
                       ("clamp_nonempty_not_restored_count", nn),
                       ("clamp_new_catastrophe_count", g)):
        check(summary[key] == value, f"summary {key} {summary[key]} != {value}")
    check(abs(summary["mean_delta_truth31_nonempty"] - mean_dt) <= 1e-12,
          "summary mean delta")

    # Validity checks re-derived independently.
    check(records[f"on64-r-s{REPEAT_SEED}"]["record"]["sha256"]
          == records[f"on64-s{REPEAT_SEED}"]["record"]["sha256"], "V2 on64")
    check(records[f"clamp-r-s{REPEAT_SEED}"]["record"]["sha256"]
          == records[f"clamp-s{REPEAT_SEED}"]["record"]["sha256"], "V2 clamp")
    noumi = {records[f"{arm}-noumi"]["record"]["sha256"]
             for arm in ("off", "on64", "clamp")}
    check(len(noumi) == 1 and None not in noumi, "V3 no-UMI identity")
    for seed in DENSE_SEEDS:
        check(records[f"trace-s{seed}"]["record"]["sha256"]
              == records[f"on64-s{seed}"]["record"]["sha256"],
              f"V4 trace wiring s{seed}")
    check(records[f"traceclamp-d-s{TRACECLAMP_SEED}"]["record"]["sha256"]
          == records[f"clamp-d-s{TRACECLAMP_SEED}"]["record"]["sha256"],
          "V4 traceclamp wiring")
    traceclamp = trace_summary(
        out / "logs" / f"traceclamp-d-s{TRACECLAMP_SEED}"
        / f"{case_name(TRACECLAMP_SEED)}.log")
    check(traceclamp["cap_with_entries"] == 0, "V5 traceclamp cap rejection")

    # Diagnostic reuse against the v17 seal, re-scored independently.
    v17_seal = {}
    for line in (args.v17_root / "evidence" / "out" / "SEAL.sha256").read_text().splitlines():
        sha, relative = line.split("  ", 1)
        v17_seal[relative] = sha
    diagnostic = json.loads((out / "diagnostic-v17.json").read_text())
    v17_summary = json.loads(
        (args.v17_root / "evidence" / "out" / "summary.json").read_text())
    for seed in DIAGNOSTIC_SEEDS:
        case = data / case_name(seed)
        for arm in ("off", "on64", "on128", "trace"):
            relative = f"{arm}-s{seed}/{case_name(seed)}.fasta"
            path = args.v17_root / "evidence" / "out" / relative
            check(digest(path) == v17_seal.get(relative),
                  f"V8 v17 seal {relative}")
            score = score_output(case, path)
            check(abs(diagnostic[str(seed)]["v17"][arm]["truth31_union_recovery"]
                      - score["truth31_union_recovery"]) <= 1e-12,
                  f"V8 v17 rescore {relative}")
        clamp_path = out / f"clamp-d-s{seed}" / f"{case_name(seed)}.fasta"
        clamp_score = score_output(case, clamp_path)
        check(abs(diagnostic[str(seed)]["v18_clamp"]["truth31_union_recovery"]
                  - clamp_score["truth31_union_recovery"]) <= 1e-12,
              f"diagnostic clamp rescore s{seed}")
        check(diagnostic[str(seed)]["v18_clamp"]["sha256"]
              == digest(clamp_path), f"diagnostic clamp digest s{seed}")
        v17 = diagnostic[str(seed)]["v17"]
        check(v17["on64"]["contig_count"] == 0, f"V8 on64 empty s{seed}")
        check(v17["on64"]["truth31_union_recovery"] == 0, f"V8 on64 T s{seed}")
        check(v17["off"]["truth31_union_recovery"] >= 0.5, f"V8 off T s{seed}")
        check(v17["on128"]["contig_count"] >= 1, f"V8 on128 nonempty s{seed}")
        check(v17_summary["per_seed"][str(seed)]["empty"], f"V8 v17 summary s{seed}")
    check(diagnostic[str(TRACECLAMP_SEED)]["v18_traceclamp"]["sha256"]
          == diagnostic[str(TRACECLAMP_SEED)]["v18_clamp"]["sha256"],
          "V4 diagnostic traceclamp")

    validity = summary["validity_failures"]
    check(summary["validity_ok"] == (not validity), "summary validity flag")
    decision = decide(e, h, g, mean_dt, binding, validity)
    check(summary["decision"] == decision,
          f"decision {summary['decision']} != {decision}")

    report = {
        "schema": "ivanka.reject-clamp-v18.verification.v1",
        "verdict": "PASS" if not problems else "FAIL",
        "problems": problems,
        "problems_count": len(problems),
        "records": len(records),
        "seal_entries": len(seal),
        "empty_count": e, "clamp_restored_count": h,
        "clamp_still_empty_count": q,
        "clamp_nonempty_not_restored_count": nn,
        "clamp_new_catastrophe_count": g,
        "mean_delta_truth31_nonempty": mean_dt,
        "binding_seeds": binding,
        "decision": decision,
        "validity_failures": validity,
    }
    (evd / "verify-v18.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
