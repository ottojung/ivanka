"""Rebind original-rival clipping reports into a proposed current evidence bundle.

Only source-bound measured primary CIGAR counts become scalar observations.
No assembly runs, automatic adoption, or candidate identity substitution.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import read_metrics_archive_publication as archive
from benchmarks.evidence_resolution import resolve
from benchmarks.qualification_dsl import RIVALS, rational
from benchmarks.work_evidence import (
    SHA64,
    integrated_versions,
    load_bundle,
    manifest,
    panel_from_snapshot,
    read_json,
    require,
)
from benchmarks.work_rival_coverage_bundle import combine
from benchmarks.work_uncovered_softclips import FLAGS, METHOD, REFERENCE_POLICY, SCHEMA


def histogram(obs):
    """Check the optional richer v1 audit fields, preserving old scalar reports."""
    if "distributions" not in obs:
        require("calculation_group" not in obs, "incomplete clipping audit fields")
        return None
    v = obs["counts"]
    lengths = obs["distributions"]["soft_clip_event_length"]
    mapq = obs["distributions"]["primary_mapped_mapq"]
    for h, low, high in ((lengths, 1, None), (mapq, 0, 255)):
        require(all(str(int(k)) == k and int(k) >= low
                    and (high is None or int(k) <= high)
                    and type(n) is int and n > 0 for k, n in h.items()),
                "invalid clipping or MAPQ histogram")
    require(sum(lengths.values()) == v["soft_clip_events"]
            and sum(int(k)*n for k, n in lengths.items()) == v["soft_clipped_bases"]
            and max(map(int, lengths), default=0) == v["soft_clip_length_max"]
            and sum(mapq.values()) == v["primary_mapped"]
            and mapq.get("0", 0) == v["mapq_zero"]
            and mapq.get("255", 0) == v["mapq_unknown"]
            and SHA64.fullmatch(obs["calculation_group"]),
            "histogram totals or calculation identity differ")
    return obs["calculation_group"]


def current_arm(run, row, tool, obs):
    base = row.get(archive.KEY, {}).get(tool)
    require(base is not None and tool not in row.get("failures", []),
            "no current successful original arm")
    archive.validate_row(run, row, tool, base)
    stage = base["stages"]["uncovered"]
    require(base["source"] == obs["source"] and stage["status"] == "measured"
            and stage["source_sha256"] == obs["uncovered_sha256"]
            and stage["provenance"] == obs["uncovered_provenance"],
            "current original arm or uncovered stage differs")
    pairs = base["sampling"]["original_pair_count"]
    v, den = obs["counts"], obs["denominators"]
    mapped, unmapped, read_bases, clipped = (v[k] for k in (
        "primary_mapped", "primary_unmapped", "read_bases", "soft_clipped_bases"))
    require(all(type(n) is int and n >= 0 for n in (pairs, mapped, unmapped, read_bases, clipped))
            and obs["original_pair_count"] == pairs and mapped+unmapped == 2*pairs
            and den["all_primary_records"] == 2*pairs
            and den["mapped_primary_records"] == mapped
            and den["mapped_primary_read_bases"] == read_bases
            and mapped > 0 and 0 <= clipped <= read_bases and read_bases > 0,
            "primary record or clipped-base denominator differs")
    value = Fraction(1000*clipped, read_bases)
    require(rational(obs["value"]) == value
            and all(SHA64.fullmatch(obs[k]) for k in ("reference_fasta_sha256", "sam_sha256")),
            "clipping value or source digest differs")
    histogram(obs)
    return value


def proposals(report, reports, *, aligner_sha, aligner_version):
    """Validate each report against the same current original-rival arms."""
    require(SHA64.fullmatch(aligner_sha) and bool(aligner_version), "aligner pin required")
    rows = {r["alias"]: (run, r) for run in manifest(report).values()
            for r in run["samples"]}
    accepted, refused, seen = [], [], set()
    explicit_missing = Counter()
    groups = {}
    rich = 0
    for reference, doc in reports:
        require((doc["schema"], doc["method"], tuple(doc["flags"]), doc["reference_policy"],
                 doc["scope"], doc["qualification_claim"], doc["binary_sha256"], doc["version"])
                == (SCHEMA, METHOD, FLAGS, REFERENCE_POLICY, "original_six_rivals",
                    False, aligner_sha, aligner_version), "unexpected clipping report policy")
        require(doc["counts"] == dict(Counter(o["status"] for o in doc["observations"])),
                "clipping report status counts differ")
        if any("calculation_group" in o or o["status"] in
               ("assembly_failed", "no_measured_assembly") for o in doc["observations"]):
            roster = defaultdict(set)
            for o in doc["observations"]:
                roster[o["sample"]].add(o["tool"])
            require(all(tools == set(RIVALS) for tools in roster.values()),
                    "incomplete explicit clipping roster")
        for obs in doc["observations"]:
            sample, tool = obs["sample"], obs["tool"]
            key = sample, tool
            require(tool in RIVALS and key not in seen, "duplicate or non-rival clipping observation")
            seen.add(key)
            try:
                run, row = rows[sample]
                status = obs["status"]
                if status == "assembly_failed":
                    require(tool in row.get("failures", []) and obs["value"] is None,
                            "current failure status differs")
                    explicit_missing[status] += 1
                    continue
                if status == "no_measured_assembly":
                    require(row.get("score", {}).get(tool) is None
                            and row.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score") is None
                            and obs["value"] is None, "current missing status differs")
                    explicit_missing[status] += 1
                    continue
                require(status == "measured", "not a measured clipping observation: " + status)
                value = current_arm(run, row, tool, obs)
                if "distributions" in obs:
                    groupkey = (sample, obs["reference_fasta_sha256"],
                                tuple(sorted(obs["source"]["reads"].items())))
                    data = (obs["calculation_group"], obs["counts"], obs["distributions"])
                    require(groups.setdefault(groupkey, data) == data,
                            "shared clipping calculation differs")
                    rich += 1
            except (OSError, KeyError, TypeError, ValueError) as exc:
                refused.append({"sample": sample, "tool": tool, "reason": str(exc)[:160]})
                continue
            accepted.append({"kind": "metric", "sample": sample, "tool": tool,
                             "metric": "soft_clip_count", "value": str(value),
                             "evidence": reference})
    return accepted, refused, {"histograms_validated": rich,
                               "unique_histogram_groups": len(groups),
                               "explicit_missing": dict(explicit_missing)}


def prepare(report, evidence, version, reports, *, snapshot, aligner_sha,
            aligner_version, out, existing_root, public):
    root = Path(existing_root)
    raw = (root/"current.json").read_bytes()
    existing = json.loads(raw)
    require(existing["snapshot"] == snapshot and existing["source"] == version["source_commit"]
            and existing["identity"] == version["identity"],
            "existing bundle is stale or incompatible; reconcile separately")
    panel = panel_from_snapshot(report, evidence, version)
    refs = {branch_data.REF: snapshot}
    _, old_res, _, old_panel, _ = load_bundle(root, refs, version, panel)
    fresh, refused, audit = proposals(public, reports, aligner_sha=aligner_sha,
                                       aligner_version=aligner_version)
    doc = {**existing, "records": combine(existing["records"], fresh)}
    out.mkdir()
    with (out/"current.json").open("x") as f:
        json.dump(doc, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    _, new_res, _, new_panel, _ = load_bundle(out, refs, version, panel)
    require(new_res == old_res, "unrelated resolutions changed")
    before = resolve(old_panel, old_res, defer_candidate_execution=True)["pending_count"]
    after = resolve(new_panel, new_res, defer_candidate_execution=True)["pending_count"]
    result = {"snapshot": snapshot, "source": version["source_commit"],
              "identity": version["identity"], "accepted_clipping": len(fresh),
              "existing_sha256": hashlib.sha256(raw).hexdigest(),
              "proposal_sha256": hashlib.sha256((out/"current.json").read_bytes()).hexdigest(),
              "new_records": len(doc["records"])-len(existing["records"]),
              "pending_before": before, "pending_after": after,
              "refused": refused, **audit, "qualification_claim": False}
    with (out/"readback.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot-repository", "existing-root", "out"):
        p.add_argument("--"+name, required=True, type=Path)
    for name in ("snapshot", "candidate-identity", "aligner-sha", "aligner-version"):
        p.add_argument("--"+name, required=True)
    p.add_argument("--report", required=True, nargs="+", type=Path)
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    report = read_json(assets["runs.json"])
    evidence = read_json(assets["assembler-evidence.json"])
    version = [v for v in integrated_versions(evidence) if v["identity"] == a.candidate_identity]
    require(len(version) == 1, "candidate must identify one current integrated image")
    reports = [(str(path.resolve()), json.loads(path.read_bytes())) for path in a.report]
    result = prepare(report, evidence, version[0], reports, snapshot=a.snapshot,
                     aligner_sha=a.aligner_sha, aligner_version=a.aligner_version,
                     out=a.out, existing_root=a.existing_root, public=json.loads(assets["runs.json"]))
    print(json.dumps({k: v for k, v in result.items() if k != "refused"}), flush=True)


if __name__ == "__main__":
    main()
