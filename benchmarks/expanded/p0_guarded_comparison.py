"""Read-only paired physical diagnostic for two independently guarded candidates."""

import argparse
import hashlib
import json
from pathlib import Path

from benchmarks.psi_acceptance import summarize
from benchmarks.weighted_alignment import WeightRegistry, covered_arm
from .gate_metrics import successful
from .p0_candidate_comparison import compare_one
from .p0_physical_evidence import (
    ROSTER, add_recovery_arguments, campaign_batches, join, recover_readback,
    identity_failure_retry_plan, recover_identity_failures, evaluate,
)

SCHEMA = "ivanka.p0.paired-guarded-diagnostic.v1"


def indexed(rows):
    result = {r["id"]: r for r in rows}
    if len(result) != len(rows) or not set(result) <= ROSTER:
        raise ValueError("invalid physical comparison roster")
    return result


def compare(experiment, incumbent):
    """Never treat absent or unsuccessful observations as zero scores."""
    old = indexed(incumbent)
    rows = []
    for alias, row in sorted(indexed(experiment).items()):
        other = old.get(alias)
        if other is None:
            rows.append({"id": alias, "status": "incumbent_missing"})
            continue
        if (row["input_sha256"] != other["input_sha256"]
                or {k: v for k, v in row["results"].items() if k != "ivanka"}
                != {k: v for k, v in other["results"].items() if k != "ivanka"}):
            raise ValueError("paired input or frozen rivals differ")
        arm = covered_arm(other["results"]["ivanka"], "real")
        if not successful(arm):
            rows.append({"id": alias, "status": "incumbent_not_success"})
            continue
        result = compare_one(row, {
            "read_fingerprint": other["input_sha256"],
            "score": arm["score"],
            "conseq_sha256": arm["output_sha256"]["conseq.csv"],
        })
        if result["status"] == "paired":
            result["experiment_covered"] = result.pop("current_covered")
            result["incumbent_covered"] = result.pop("archived_covered")
        elif result["status"] == "current_not_success":
            result["status"] = "experiment_not_success"
        rows.append(result)
    pairs = [r["delta"] for r in rows if r["status"] == "paired"]
    return {"schema": SCHEMA, "experiment_observed": len(experiment),
            "incumbent_observed": len(incumbent), "paired": len(pairs),
            "wins": sum(d > 0 for d in pairs), "losses": sum(d < 0 for d in pairs),
            "ties": sum(d == 0 for d in pairs),
            "psi": summarize(pairs, interval_certificate=True) if pairs else None,
            "cohort_complete": len(pairs) == len(ROSTER),
            "qualification_claim": False, "rows": rows}


IDENTITY_REVIEW_SCHEMA = "ivanka.p0.experimental-identity-retry-proposal.v1"


def review_identity_retries(rows, batches, image, commit, *, proposal,
                            proposal_sha, reviewer, retries):
    """Explicit review of exact failed experimental arms, never automatic.

    The historical cause is not inferred from a later successful attempt.
    The proposal binds the exact old failure and the existing narrow
    identity-failure recovery verifies the fresh successful same-input CID.
    """
    path = Path(proposal)
    if path.is_symlink() or not path.is_file():
        raise ValueError("experimental identity proposal must be a regular file")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != proposal_sha or not reviewer.strip():
        raise ValueError("experimental identity review pin or reviewer differs")
    doc = json.loads(raw)
    if (set(doc) != {"schema", "image", "commit", "proposals"}
            or doc["schema"] != IDENTITY_REVIEW_SCHEMA
            or doc["image"] != image or doc["commit"] != commit
            or not isinstance(doc["proposals"], list) or not doc["proposals"]):
        raise ValueError("experimental identity proposal identity differs")
    proposed = doc["proposals"]
    allowed = {Path(b).resolve() for b in batches}
    roots = [Path(r["batch"]).resolve() for r in proposed]
    if len(roots) != len(set(roots)) or not set(roots) <= allowed:
        raise ValueError("experimental identity proposal names foreign or duplicate batches")
    actual = identity_failure_retry_plan(roots, image, commit)
    if actual != proposed:
        raise ValueError("experimental original identity failure proof differs")
    result, recovered = recover_identity_failures(rows, actual, retries, image, commit)
    return result, [{**r, "proposal_sha256":proposal_sha, "reviewer":reviewer,
                     "historical_cause_proven":False} for r in recovered]



def gate_reports(incumbent, experiment, registry, *, paired_sha, baseline_sha,
                 weight_sha, incumbent_identity, experiment_identity):
    """Re-evaluate both private gates with their own seven-tool denominators."""
    reports = {"schema":"ivanka.p0.guarded-candidate-gates.v1",
               "paired_report_sha256":paired_sha,
               "baseline_sha256":baseline_sha,
               "weight_registry_sha256":weight_sha}
    for name, rows, (image, commit) in (
            ("incumbent", incumbent, incumbent_identity),
            ("experiment", experiment, experiment_identity)):
        result = evaluate(rows, weight_registry=registry)
        reports[name] = {**result, "candidate_image":image,
                         "candidate_source_commit":commit}
    return reports


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "weight-registry", "out"):
        p.add_argument("--" + name, required=True, type=Path)
    for name in ("baseline-sha256", "weight-registry-sha256", "image", "commit",
                 "experiment-image", "experiment-commit"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--batch", action="append", default=[], type=Path)
    p.add_argument("--campaign", action="append", default=[], nargs=2)
    p.add_argument("--experiment-campaign", action="append", required=True, nargs=2)
    add_recovery_arguments(p)
    p.add_argument("--experiment-rss-collateral-incident", nargs=5, default=None,
                   metavar=("PROPOSAL", "PROPOSAL_SHA256", "SNAPSHOT", "LEASE_SHA256", "WATCHDOG_SHA256"))
    p.add_argument("--experiment-rss-collateral-reviewer", default=None)
    p.add_argument("--experiment-rss-collateral-retry", action="append", nargs=2, default=[],
                   metavar=("BATCH", "RESULTS_SHA256"))
    p.add_argument("--experiment-identity-proposal", nargs=2,
                   metavar=("PROPOSAL", "PROPOSAL_SHA256"))
    p.add_argument("--experiment-identity-reviewer")
    p.add_argument("--experiment-identity-retry", action="append", nargs=2, default=[],
                   metavar=("BATCH", "RESULTS_SHA256"))
    p.add_argument("--gate-out", type=Path,
                   help="separate actual P0 evaluations of both verified candidates against frozen rivals")
    a = p.parse_args()
    if a.gate_out is not None and (a.gate_out.exists() or a.gate_out.resolve()==a.out.resolve()):
        p.error("gate report requires a fresh distinct output")
    if a.image == a.experiment_image or a.commit == a.experiment_commit:
        p.error("distinct candidate identities required")
    direct_pins = [[str(path.resolve()), hashlib.sha256((path/"results.jsonl").read_bytes()).hexdigest()]
                   for path in a.batch]
    incumbent_batches = list(a.batch)
    for root, pin in a.campaign:
        incumbent_batches.extend(campaign_batches(Path(root), pin, a.image, a.commit))
    experiment_batches = []
    for root, pin in a.experiment_campaign:
        experiment_batches.extend(campaign_batches(
            Path(root), pin, a.experiment_image, a.experiment_commit))
    incumbent = join(a.baseline, a.baseline_sha256, incumbent_batches, a.image, a.commit)
    incumbent, recovery = recover_readback(incumbent, incumbent_batches, a, p)
    experiment = join(a.baseline, a.baseline_sha256, experiment_batches,
                      a.experiment_image, a.experiment_commit)
    experiment_recovery = []
    if any((a.experiment_rss_collateral_incident, a.experiment_rss_collateral_reviewer,
            a.experiment_rss_collateral_retry)):
        if not all((a.experiment_rss_collateral_incident, a.experiment_rss_collateral_reviewer,
                    a.experiment_rss_collateral_retry)):
            p.error("experimental RSS collateral recovery requires pinned incident, review and retry")
        from .p0_rss_collateral import recover_reviewed
        incident, pin, snapshot, lease_sha, watchdog_sha = a.experiment_rss_collateral_incident
        experiment, experiment_recovery = recover_reviewed(
            experiment, experiment_batches, a.experiment_image, a.experiment_commit,
            incident=incident, incident_sha=pin, snapshot=snapshot, lease_sha=lease_sha,
            watchdog_sha=watchdog_sha, reviewer=a.experiment_rss_collateral_reviewer,
            retries=a.experiment_rss_collateral_retry)
    identity_recovery = []
    if any((a.experiment_identity_proposal, a.experiment_identity_reviewer,
            a.experiment_identity_retry)):
        if not all((a.experiment_identity_proposal, a.experiment_identity_reviewer,
                    a.experiment_identity_retry)):
            p.error("experimental identity recovery requires pinned proposal, review and retry")
        proposal, pin = a.experiment_identity_proposal
        experiment, identity_recovery = review_identity_retries(
            experiment, experiment_batches, a.experiment_image, a.experiment_commit,
            proposal=proposal, proposal_sha=pin, reviewer=a.experiment_identity_reviewer,
            retries=a.experiment_identity_retry)
    registry = WeightRegistry(a.weight_registry, a.weight_registry_sha256)
    report = compare(registry.attach_rows(experiment), registry.attach_rows(incumbent))
    if any(hashlib.sha256((Path(path)/"results.jsonl").read_bytes()).hexdigest()!=pin
           for path,pin in direct_pins):
        raise ValueError("direct incumbent batch changed during paired readback")
    report.update(incumbent_batch_pins=direct_pins,
                  incumbent_image=a.image, incumbent_commit=a.commit,
                  experiment_image=a.experiment_image, experiment_commit=a.experiment_commit,
                  baseline_sha256=a.baseline_sha256,
                  weight_registry_sha256=a.weight_registry_sha256,
                  incumbent_campaign_pins=a.campaign,
                  experiment_campaign_pins=a.experiment_campaign,
                  experiment_reviewed_rss_collateral_recoveries=experiment_recovery,
                  experiment_reviewed_identity_recoveries=identity_recovery, **recovery)
    with a.out.open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
    print("P0_GUARDED_PAIRED", report["paired"], "wins", report["wins"],
          "losses", report["losses"], "ties", report["ties"])
    if a.gate_out is not None:
        # The paired comparison has a common scale for the two candidates.
        # Each private gate must instead use its own original seven-tool
        # roster and all comparable observations. Never reuse paired deltas.
        evaluations = gate_reports(
            incumbent, experiment, registry, paired_sha=hashlib.sha256(a.out.read_bytes()).hexdigest(),
            baseline_sha=a.baseline_sha256, weight_sha=a.weight_registry_sha256,
            incumbent_identity=(a.image, a.commit),
            experiment_identity=(a.experiment_image, a.experiment_commit))
        with a.gate_out.open("x") as f:
            json.dump(evaluations, f, indent=2, sort_keys=True)
            f.write("\n")



if __name__ == "__main__":
    main()
