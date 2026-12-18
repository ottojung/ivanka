"""Build one candidate-specific inspection bundle from retained evidence.

Use the existing signed-snapshot readers and source-bound diagnostic
readback. Never copy measurements or facts between candidate identities,
select a qualification target, or edit the shared work bundle.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.evidence_resolution import resolve
from benchmarks.qualification_dsl import CANDIDATE, RIVALS
from benchmarks.work_candidate_synthetic_diagnostics import records, version_for
from benchmarks.work_evidence import (
    SCHEMA, integrated_versions, load_bundle, panel_from_snapshot, profile,
    read_cohort, read_json, require,
)
from benchmarks.work_retained_rival_refresh import reconcile_superseded, revalidate_records
from benchmarks.work_rival_coverage_bundle import combine


def read_bundle(root):
    doc = json.loads((Path(root) / "current.json").read_bytes())
    require(doc.get("schema") == SCHEMA and isinstance(doc.get("records"), list),
            "unsupported work evidence bundle")
    return doc


def rival_records(doc):
    """Reuse only original-rival observations and whole rival resolution batches."""
    selected = []
    for record in doc["records"]:
        kind = record["kind"]
        if kind in ("metric", "resolution") and record.get("tool") in RIVALS:
            selected.append(record)
        elif kind == "resolution_batch" and record["members"] and all(
                m["tool"] in RIVALS for m in record["members"]):
            selected.append(record)
    return selected


def candidate_records(doc, version):
    require(doc["identity"] == version["identity"]
            and doc["source"] == version["source_commit"],
            "prior candidate bundle identifies another image or source")
    return [r for r in doc["records"]
            if (r["kind"] == "metric" and r.get("tool") == CANDIDATE)
            or (r["kind"] == "resolution_batch" and r["members"]
                and all(m["tool"] == CANDIDATE for m in r["members"]))]


def prepare(report, evidence, public, *, snapshot, identity, rival_root,
            candidate_root=None, reports=(), aligner_sha, aligner_version, out):
    versions = [v for v in integrated_versions(evidence) if v["identity"] == identity]
    require(len(versions) == 1, "candidate must identify one current integrated image")
    version = versions[0]
    rival = read_bundle(rival_root)
    common = rival_records(rival)
    prior = candidate_records(read_bundle(candidate_root), version) if candidate_root else []
    kwargs = {"aligner_sha": aligner_sha, "aligner_version": aligner_version}
    # Under an adopted intent 024 cohort, inspect the same replacement-input
    # panel the live graph uses. Superseded original-input records are
    # removed and counted, exactly as the retained refresh does.
    cohort = read_cohort(rival_root, report) or {}
    panel = panel_from_snapshot(report, evidence, version, cohort or None)
    common, superseded = reconcile_superseded(common, panel, cohort)
    prior, prior_superseded = reconcile_superseded(prior, panel, cohort)
    superseded = {k: superseded[k] + prior_superseded[k] for k in superseded}
    # The old snapshot label need not match. Each reused value must match its
    # cited report and current signed observation, not merely its alias.
    revalidate_records(public, common + prior, version=version, panel=panel, cohort=cohort,
                       evidence=evidence,
                       **kwargs)
    fresh = []
    for path in reports:
        path = Path(path).resolve()
        report = json.loads(path.read_bytes())
        # A rival report names its frozen replacement-input image; a candidate
        # report must name the candidate under inspection.
        named = report.get("binding") if isinstance(report, dict) else None
        arm = (version_for(evidence, named) if isinstance(named, dict) and "tool" in named
               else version)
        fresh.extend(records(arm, report, str(path), **kwargs))
    merged = combine(common + prior, fresh)
    binding = {"schema": SCHEMA, "snapshot": snapshot,
               "source": version["source_commit"], "identity": identity}
    doc = {**binding, "records": merged}
    out = Path(out)
    out.mkdir()
    with (out / "current.json").open("x") as stream:
        json.dump(doc, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    facts, resolutions, noise, observed, tag = load_bundle(
        out, {branch_data.REF: snapshot}, version, panel)
    require(not facts and not noise and tag is None, "inspection carried unrelated facts")
    candidate = [r for r in merged if r.get("tool") == CANDIDATE]
    prior_metrics = sum(r["kind"] == "metric" for r in prior)
    candidate_resolutions = [r for r in prior if r["kind"] == "resolution_batch"]
    result = {
        "snapshot": snapshot, "source": version["source_commit"], "identity": identity,
        "rival_source_snapshot": rival["snapshot"],
        "rival_record_count": len(common),
        "ignored_rival_bundle_records": len(rival["records"]) - len(rival_records(rival)),
        "cohort_replaced_parents": len(cohort),
        "superseded_records": superseded,
        "prior_candidate_records": prior_metrics,
        "new_candidate_records": len(candidate) - prior_metrics,
        "candidate_resolved_metrics": sum(len(r["members"]) for r in candidate_resolutions),
        "candidate_record_count": len(candidate),
        "candidate_metrics": dict(sorted(Counter(r["metric"] for r in candidate).items())),
        "pending": resolve(observed, resolutions, defer_candidate_execution=True)["pending_count"],
        "profile": profile(version, observed),
        "inspection_only": True, "qualification_claim": False,
    }
    with (out / "readback.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("snapshot-repository", "rival-root", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("snapshot", "candidate-identity", "aligner-sha", "aligner-version"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--candidate-root", type=Path)
    p.add_argument("--report", type=Path, nargs="+", default=[])
    a = p.parse_args()
    assets = branch_data.unpack(branch_data.read_local_commit(a.snapshot_repository, a.snapshot))
    result = prepare(read_json(assets["runs.json"]), read_json(assets["assembler-evidence.json"]),
                     json.loads(assets["runs.json"]), snapshot=a.snapshot,
                     identity=a.candidate_identity, rival_root=a.rival_root,
                     candidate_root=a.candidate_root, reports=a.report,
                     aligner_sha=a.aligner_sha, aligner_version=a.aligner_version, out=a.out)
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
