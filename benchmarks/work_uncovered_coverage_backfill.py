"""Calculate uncovered exact coverage on retained, authenticated original rival outputs.

One serial calculation per case, grouping equal sequences only within the
same original read pair. The frozen MiCall exact-coverage function sees
each distinct selected sequence as a separate contig. No assembly, mapping,
reference, shared-state edits, or candidate substitution.
"""
import argparse
from collections import Counter
from fractions import Fraction
import csv
import hashlib
import io
import json
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import exact_likelihood_worker as worker
from benchmarks.assembler_bench import read_metrics_archive_publication as archive_pub
from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks.assembler_bench.exact_cache import SOURCE_SHA256
from benchmarks.assembler_bench.public_case_metrics import validate_exact_profiles
from benchmarks.assembler_bench.px_exact_source import calculator
from benchmarks.produce_exact_coverage import longest_max_conseq, summarize
from benchmarks.qualification_dsl import RIVALS
from benchmarks.work_evidence import integrated_versions, manifest
from benchmarks.work_exact_coverage import longest_uncovered, same_sequence_coverage

SCHEMA = "ivanka.uncovered-exact-coverage-backfill.v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def bind_arm(run, row, tool, sources):
    """Rebind the prior signed arm and its retained uncovered output."""
    base = row.get(archive_pub.KEY, {}).get(tool)
    if base is None:
        return None, {"status": "no_bound_prior_arm"}
    archive_pub.validate_row(run, row, tool, base)
    old = base["stages"]["uncovered"]
    if old["status"] != "measured":
        return None, {"status": "uncovered_stage_not_verified"}
    ar = sources.archive_for(base)
    archive_pub.verify_sources(base, ar)
    actual, evidence, paths, covered, uncovered, pin, provenance = ar.sources(row["alias"], tool)
    require(actual == base["source"] and evidence == base["archive"] and uncovered is not None
            and old["source_sha256"] == {"conseq_all.csv": pin}
            and old["provenance"] == provenance, "source binding differs")
    selected = longest_uncovered(Path(uncovered).read_bytes(), pin)
    bound = (base, ar, tuple(Path(p) for p in paths), covered, selected)
    return bound, {"source": actual, "uncovered_sha256": pin,
                   "uncovered_provenance": provenance}


def calculate_group(calc, paths, sequences):
    """Run the pinned implementation once on distinct selected sequences."""
    unique = list(dict.fromkeys(sequences))
    if not unique:
        return {}
    require(all(isinstance(s, str) and s for s in unique), "empty selected sequence")
    names = {f"c{i}": s for i, s in enumerate(unique)}
    stream = io.StringIO()
    w = csv.DictWriter(stream, ["ref", "sequence"], lineterminator="\n")
    w.writeheader()
    for name, seq in names.items():
        w.writerow({"ref": name, "sequence": seq})
    stream.seek(0)
    full, inner, returned = calc(*paths, stream, 70)
    require(returned == names and set(full) == set(inner) == set(names),
            "calculator returned different contigs")
    result = {}
    for name, seq in names.items():
        tracks = {}
        digests = {}
        for label, values in (("exact_coverage", full[name]),
                              ("exact_coverage_overlapped", inner[name])):
            depths = [int(v) for v in values]
            require(len(depths) == len(seq) and min(depths) >= 0
                    and all(v == d for v, d in zip(values, depths, strict=True)),
                    "invalid calculator depths")
            tracks[label] = summarize(depths)
            digests[label] = hashlib.sha256(
                json.dumps(depths, separators=(",", ":")).encode()).hexdigest()
        require(all(0 <= b <= a for a, b in zip(full[name], inner[name], strict=True)),
                "inner coverage exceeds full span")
        zero = tracks["exact_coverage"]["zero_count"]
        n = len(seq)
        result[seq] = {"status": "calculated", "value": str(Fraction(n-zero, n)),
                       "length": n, "covered_bases": n-zero, "zero_bases": zero,
                       "selected_sequence_sha256": hashlib.sha256(seq.encode()).hexdigest(),
                       "implementation_sha256": SOURCE_SHA256, "overlap_size": 70,
                       "track_sha256": digests, "tracks": tracks}
    return result


def reused_profile(row, tool, bound):
    base, _, _, covered, selected = bound
    profile = row.get("exact_profiles", {}).get(tool)
    if profile is None:
        return None
    _, old = longest_max_conseq(covered)
    require(core.sha(covered) == base["source"]["covered_sha256"],
            "covered stage digest differs")
    value = same_sequence_coverage(profile, row["diagnostics"][tool], old, selected)
    return value if value["status"] == "recovered" else None


def measure_case(run, row, sources, calc, *, compare_scalar=False, reuse=True):
    """Return one case's results, retaining explicit missingness."""
    records, pending = [], []
    paths, reads = None, None
    validate_exact_profiles(row, run["tools"])
    for tool in RIVALS:
        if tool in row.get("failures", []):
            continue
        if (row.get("score", {}).get(tool) is None and
                row.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score") is None):
            continue
        rec = {"sample": row["alias"], "tool": tool}
        try:
            bound, evidence = bind_arm(run, row, tool, sources)
            rec.update(evidence)
            if bound is None:
                records.append(rec)
                continue
            base, ar, inputs, _, selected = bound
            if selected is None:
                rec["status"] = "no_eligible_uncovered_sequence"
                archive_pub.verify_sources(base, ar)
                records.append(rec)
                continue
            prior = reused_profile(row, tool, bound) if reuse else None
            if prior is not None:
                archive_pub.verify_sources(base, ar)
                records.append({**rec, **prior})
                continue
            if paths is None:
                paths, reads = inputs, base["source"]["reads"]
            require(paths == inputs and reads == base["source"]["reads"],
                    "case has inconsistent original input pairs")
            pending.append((rec, bound))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            records.append({**rec, "status": "source_unavailable_or_inconsistent",
                            "reason": type(exc).__name__ + ": " + str(exc)[:160]})
    sequences = [bound[-1] for _, bound in pending]
    if sequences:
        calculated = calculate_group(calc, paths, sequences)
        if compare_scalar:
            for seq, result in calculated.items():
                require(calculate_group(calc, paths, [seq])[seq] == result,
                        "grouped and independent scalar coverage disagree")
        for rec, (base, ar, _, _, selected) in pending:
            try:
                archive_pub.verify_sources(base, ar)
                records.append({**rec, **calculated[selected]})
            except (OSError, ValueError, KeyError, TypeError) as exc:
                records.append({**rec, "status": "source_unavailable_or_inconsistent",
                                "reason": type(exc).__name__ + ": " + str(exc)[:160]})
    return sorted(records, key=lambda r: RIVALS.index(r["tool"]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    core.arguments(p)
    p.add_argument("--snapshot-repository", type=Path, required=True)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--candidate-identity", required=True)
    p.add_argument("--aliases", nargs="+")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--registry-versions", type=Path)
    p.add_argument("--no-reuse", action="store_true")
    p.add_argument("--compare-scalar", action="store_true",
                   help="independently repeat each grouped calculation; use for bounded controls")
    a = vars(p.parse_args())
    repo, sha, candidate, aliases, out, versions, no_reuse, scalar = (
        a.pop(k) for k in ("snapshot_repository", "snapshot", "candidate_identity",
                           "aliases", "out", "registry_versions", "no_reuse", "compare_scalar"))
    data = branch_data.unpack(branch_data.read_local_commit(repo, sha))
    report = json.loads(data["runs.json"])
    evidence = json.loads(data["assembler-evidence.json"])
    selected = [v for v in integrated_versions(evidence) if v["identity"] == candidate]
    require(len(selected) == 1, "candidate must identify one integrated image")
    runs = manifest(report)
    known = {r["alias"] for run in runs.values() for r in run["samples"]}
    require(not aliases or set(aliases) <= known and len(set(aliases)) == len(aliases),
            "unknown or duplicate requested alias")
    sources = worker.Sources(a, a["remap_root"] or a["real_root"], versions_dir=versions)
    calc = calculator()
    out.mkdir()
    records = []
    counts = Counter()
    # A complete case line is durable progress; never resume an old snapshot
    # implicitly. The final proposal is written only after the selected roster.
    with (out / "cases.jsonl").open("x", buffering=1) as journal:
        for run in runs.values():
            for row in run["samples"]:
                if aliases and row["alias"] not in aliases:
                    continue
                group = measure_case(run, row, sources, calc, compare_scalar=scalar, reuse=not no_reuse)
                records.extend(group)
                counts.update(r["status"] for r in group)
                journal.write(json.dumps({"sample": row["alias"], "observations": group},
                                         sort_keys=True, allow_nan=False)+"\n")
                print(row["alias"], json.dumps(dict(counts), sort_keys=True), flush=True)
    final = out / "report.json"
    output = {"schema": SCHEMA, "snapshot": sha, "source": selected[0]["source_commit"],
              "identity": candidate, "scope": "original_six_rivals", "qualification_claim": False,
              "implementation_sha256": SOURCE_SHA256, "comparison_scalar": scalar,
              "counts": dict(counts), "observations": records,
              "proposed_records": [{"kind": "metric", "sample": r["sample"], "tool": r["tool"],
                                    "metric": "exact_coverage", "value": r["value"],
                                    "evidence": str(final.resolve())}
                                   for r in records if r["status"] in ("calculated", "recovered")]}
    with final.open("x") as f:
        json.dump(output, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print("COMPLETE", json.dumps(dict(counts), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
