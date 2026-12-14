"""Prepare one coherent release from a complete selected input inventory.

This is a fresh, non-executing plan: never reuse another candidate's attempts,
never authorize a grant, never register or launch a campaign. Preserve exact
existing rival terminals and separate earlier issuance from genuinely fresh
review candidates. The runtime must recheck every admission and grant.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "benchmarks")]
from benchmarks.expanded import p1_bounded_pilot_runner as runner  # noqa: E402
from benchmarks.expanded import p1_selected_qualification as qualification  # noqa: E402
from benchmarks.expanded import p1_selected_readback as readback  # noqa: E402
from benchmarks.fail_closed_guard import resource_pool  # noqa: E402
from scripts import p1_selected_queue as queue  # noqa: E402
from scripts import p1_selected_candidate_switch as switch  # noqa: E402
from scripts import core_parallel_campaign as core  # noqa: E402

SCHEMA = "ivanka.release.fresh-campaign-plan.v1"
PHYSICAL_SCHEMA = "ivanka.release.physical-campaign-plan.v1"
require = queue.require


def screen_rivals(inventory, records):
    """Classify pending frozen rivals by exact current launcher novelty rule.

    Existing multi-case grants may require further owner reconciliation.
    No-match is not execution authority, and the real issuance remains
    serialized by the existing core launcher.
    """
    records = list(records)
    blocked, novel = [], []
    for group in inventory["replacement_rival_pending_groups"]:
        candidates = []
        for case in group["cases"]:
            key = hashlib.sha256(json.dumps([case], sort_keys=True).encode()).hexdigest()
            bindings = {"cases_sha256": key, "calibration_rival": {"tool": group["tool"]},
                        "image": group["image"], "source_commit": group["source"]}
            previous = dict(core.matching_frozen_grants(records, bindings))
            if previous:
                blocked.append({"tool": group["tool"], "case": case, "plan_sha256": group["plan_sha256"],
                                "prior_single_case_grants": previous})
            else:
                candidates.append(case)
        if candidates:
            novel.append({**group, "cases": candidates})
    return novel, blocked


def candidate_contract(receipt_path, receipt_pin, runner_path, runner_pin):
    source = runner.RELEASE_PORTABLE_SOURCE
    plan_path, plan_pin, _schema = runner.portable_plan_identity(source)
    contract = switch.candidate(receipt_path, receipt_pin, runner_path, runner_pin,
                                portable_plan_path=plan_path, portable_plan_pin=plan_pin)
    require(contract["source"] == source, "not the exact prepared coherent release candidate")
    verified = runner.verify_portable_postbuild_receipt(receipt_path, expected_sha=receipt_pin,
                                                         source_commit=source)
    require(verified["image"] == contract["image"], "postbuild image identity differs")
    return contract


def physical_descriptor(contract, *, owner, campaign_out):
    """One complete physical lane, independent of synthetic admission."""
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", owner) is not None, "invalid owner")
    require(contract["tool"] == "ivanka", "not the candidate")
    campaign_out = Path(campaign_out)
    require(campaign_out.is_absolute() and campaign_out.resolve() == campaign_out,
            "noncanonical physical campaign output")
    physical = [f"physical-canary-R{i:03d}" for i in range(1, 199)]
    spec, spec_pin = runner.load_pinned_json(
        runner.RELEASE_PHYSICAL_SPEC, runner.RELEASE_PHYSICAL_SPEC_SHA256,
        label="release physical spec")
    require(set(spec["cases"]) == set(physical), "physical release roster differs")
    require(len({(r["r1_sha256"], r["r2_sha256"])
                 for r in spec["cases"].values()}) == len(physical),
            "physical release inputs are not distinct")
    return {**contract, "priority": 0, "slots": 1,
            "owner": owner + "-physical", "out": str(campaign_out),
            "spec_path": str(runner.RELEASE_PHYSICAL_SPEC), "spec_sha256": spec_pin,
            "cases": physical, "launch_authority": False}


def prepare_physical(*, receipt_path, receipt_pin, out, owner, runner_path):
    """Prepare P0 without requiring P1 witnesses; never execute the descriptor."""
    contract = candidate_contract(receipt_path, receipt_pin, runner_path, core.sha(runner_path))
    out = Path(out)
    require(out.is_absolute() and out.resolve() == out and not out.exists(),
            "fresh canonical output required")
    descriptor = physical_descriptor(contract, owner=owner, campaign_out=out / "physical-campaign")
    report = {"schema": PHYSICAL_SCHEMA, "qualification_claim": False,
              "launch_authority": False, "owner": owner, "physical": descriptor}
    out.mkdir(mode=0o700)
    resource_pool._create(out / "physical-campaign-plan.json", report)
    return report


def reuse_physical(path, pin, contract):
    """Validate and retain one earlier physical plan, never allocate another lane."""
    doc = queue.pinned(path, pin)
    require(set(doc) == {"schema", "qualification_claim", "launch_authority", "owner", "physical"}
            and doc["schema"] == PHYSICAL_SCHEMA
            and doc["qualification_claim"] is False and doc["launch_authority"] is False,
            "invalid prior physical plan")
    earlier = doc["physical"]
    prior = candidate_contract(Path(earlier["receipt_path"]), earlier["receipt_sha256"],
                               Path(earlier["runner_path"]), earlier["runner_sha256"])
    # Paths may differ after a source-only merge; retain the earlier actual
    # paths and require the same source, image and pinned receipt/entrypoint bytes.
    require(all(prior[key] == contract[key] for key in
                ("tool", "source", "image", "receipt_sha256", "runner_sha256")),
            "prior physical plan uses a different candidate")
    expected = physical_descriptor(prior, owner=doc["owner"],
                                   campaign_out=Path(path).parent / "physical-campaign")
    require(earlier == expected, "prior physical descriptor differs")
    require(queue.pinned(path, pin) == doc, "prior physical plan changed during verification")
    return expected


def create_lanes(inv, contract, *, inventory_path, inventory_pin, owner,
                 rival_runner, rival_runner_pin, grants, priority_original=(),
                 priority_replacement=()):
    """Pure partition, with all 464 exact candidate inputs and no borrowed arms."""
    require(inv["schema"] == queue.selected.SCHEMA and inv["all_witnessed"] is True
            and inv["cohort_adopted"] is False and inv["qualification_claim"] is False
            and inv["unresolved_parents"] == [], "complete verified selection required")
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", owner) is not None, "invalid owner")
    require(contract["tool"] == "ivanka", "not the candidate")
    originals = switch.ordered(inv["original_candidate_cases"], list(priority_original))
    replacements = {r["case"]: r for r in inv["replacement_candidate_cases"]}
    parents = {r["parent"] for r in replacements.values()}
    require(len(replacements) == len(parents) == len(inv["replacement_candidate_cases"])
            and not set(originals) & parents
            and len(originals) + len(parents) == qualification.CANONICAL_CASES,
            "incomplete or duplicate selected candidate roster")
    repl_order = switch.ordered(list(replacements), list(priority_replacement))
    base = {"schema": queue.SCHEMA, "qualification_claim": False, "slots": 1,
            "inventory_path": str(inventory_path), "inventory_sha256": inventory_pin,
            "admission_wait_seconds": 1800, "require_novel_frozen_grants": True}
    lanes = {}
    if originals:
        lanes["original"] = {**base, "owner": owner + "-original", "batches": [
            {**contract, "kind": "original", "cases": group} for group in switch.chunks(originals, 8)]}
    groups = {}
    for case in repl_order:
        row = replacements[case]
        groups.setdefault((row["plan_path"], row["plan_sha256"]), []).append(case)
    if groups:
        lanes["replacement"] = {**base, "owner": owner + "-replacement", "batches": [
            {**contract, "kind": "replacement", "plan_path": path, "plan_sha256": pin, "cases": group}
            for (path, pin), cases in groups.items() for group in switch.chunks(cases, 4)]}
    novel, blocked = screen_rivals(inv, grants)
    for group in sorted(novel, key=lambda g: (g["tool"], g["plan_sha256"])):
        name = "rival-" + group["tool"]
        lane = lanes.setdefault(name, {**base, "owner": owner + "-" + name, "batches": []})
        for cases in switch.chunks(group["cases"], 4):
            lane["batches"].append({**group, "kind": "replacement", "cases": cases,
                                    "runner_path": str(rival_runner), "runner_sha256": rival_runner_pin})
    tasks = set()
    for lane in lanes.values():
        observed = queue.validate(lane, inv)
        require(not tasks & observed, "duplicate task across release lanes")
        tasks.update(observed)
    candidate_tasks = {case for tool, case in tasks if tool == "ivanka"}
    require(candidate_tasks == set(originals) | set(replacements),
            "release lanes omit a candidate attempt")
    pending = {(g["tool"], case) for g in inv["replacement_rival_pending_groups"] for case in g["cases"]}
    blocked_set = {(r["tool"], r["case"]) for r in blocked}
    planned = tasks - {("ivanka", c) for c in candidate_tasks}
    require(not planned & blocked_set and planned | blocked_set == pending,
            "rival pending partition differs")
    return lanes, blocked, {"candidate_original": len(originals), "candidate_replacement": len(replacements),
                             "rival_fresh_review": len(planned), "rival_prior_issuance": len(blocked_set),
                             "physical": 198}


def prepare(*, selection_path, selection_pin, inventory_path, inventory_pin, original_registry,
            plan_paths, receipt_path, receipt_pin, out, owner, grant_directory,
            runner_path, rival_runner, physical_plan_path=None, physical_plan_pin=None):
    # Full witness and independent inventory replay precedes any plan write.
    doc, inv, _ = qualification.verified_inventory(selection_path, selection_pin, inventory_path,
        inventory_pin, original_registry, plan_paths)
    qualification.witness_identity(doc, inv, selection_path, selection_pin, inventory_path,
                                   inventory_pin, original_registry)
    contract = candidate_contract(receipt_path, receipt_pin, runner_path, core.sha(runner_path))
    rival_runner = Path(rival_runner)
    require(rival_runner.is_absolute() and rival_runner.resolve() == rival_runner
            and rival_runner.is_file(), "noncanonical frozen-rival launcher")
    out = Path(out)
    require(out.is_absolute() and out.resolve() == out and not out.exists(),
            "fresh canonical output required")
    require((physical_plan_path is None) == (physical_plan_pin is None),
            "prior physical plan and digest required together")
    physical = (physical_descriptor(contract, owner=owner, campaign_out=out / "physical-campaign")
                if physical_plan_path is None else
                reuse_physical(physical_plan_path, physical_plan_pin, contract))
    if physical_plan_path is not None:
        prior_root = Path(physical_plan_path).parent
        require(not out.is_relative_to(prior_root) and not prior_root.is_relative_to(out),
                "combined plan output overlaps prior physical plan")
    grant_directory = Path(grant_directory)
    require(grant_directory == runner.SLOT_AUTH_ROOT / "parallel-grants",
            "release plan must observe the canonical frozen grant directory")
    grants = list(core.historical_grants(grant_directory))
    lanes, blocked, counts = create_lanes(inv, contract, inventory_path=inventory_path,
        inventory_pin=inventory_pin, owner=owner, rival_runner=rival_runner,
        rival_runner_pin=core.sha(rival_runner), grants=grants)
    out.mkdir(mode=0o700)
    descriptors = []
    for label, lane in sorted(lanes.items()):
        path = out / (label + "-plan.json")
        resource_pool._create(path, lane)
        descriptors.append({"plan_path": str(path), "plan_sha256": core.sha(path),
                            "out": str(out / (label + "-queue"))})
    spec = {"schema": readback.SCHEMA, "qualification_claim": False,
            "inventory_path": str(inventory_path), "inventory_sha256": inventory_pin,
            "candidate_source": contract["source"], "candidate_image": contract["image"],
            "lanes": descriptors, "original_batches": [], "calibration_readbacks": []}
    path = out / "selected-readback-spec.json"
    resource_pool._create(path, spec)
    grant_pins = {key: pin for key, pin, _ in grants}
    report = {"schema": SCHEMA, "qualification_claim": False, "launch_authority": False,
              "cohort_adopted": False, "candidate": contract, "selection_sha256": selection_pin,
              "inventory_sha256": inventory_pin, "counts": counts,
              "readback_spec": {"path": str(path), "sha256": core.sha(path)},
              "prior_grants": {"count": len(grants),
                               "sha256": qualification.digest_json(grant_pins),
                               "directory": str(grant_directory)},
              "blocked_rival_tasks": blocked,
              "physical_cases": physical["cases"],
              "physical": physical,
              "note": "Preparation only; exact live guard and serialized novel grant checks remain mandatory."}
    if physical_plan_path is not None:
        report["reused_physical_plan"] = {"path": str(physical_plan_path),
                                           "sha256": physical_plan_pin}
    resource_pool._create(out / "release-campaign-plan.json", report)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--physical-only", action="store_true",
                   help="prepare only the full physical lane, without synthetic admission")
    for name in ("selection", "inventory"):
        p.add_argument("--" + name, type=Path)
        p.add_argument("--" + name + "-sha256")
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--receipt-sha256", required=True)
    p.add_argument("--original-registry", type=Path)
    p.add_argument("--plan", nargs=2, action="append", default=[], metavar=("PATH", "SHA256"))
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--owner", required=True)
    p.add_argument("--grant-directory", type=Path, default=runner.SLOT_AUTH_ROOT / "parallel-grants")
    p.add_argument("--prior-physical-plan", type=Path)
    p.add_argument("--prior-physical-plan-sha256")
    a = p.parse_args(argv)
    launcher = BASE / "scripts/p0_p1_coherent_release_runner.py"
    p1 = (a.selection, a.selection_sha256, a.inventory, a.inventory_sha256,
          a.original_registry)
    if a.physical_only:
        if any(x is not None for x in (*p1, a.prior_physical_plan,
                                       a.prior_physical_plan_sha256)) or a.plan:
            p.error("physical-only preparation cannot include P1 or prior physical plans")
        result = prepare_physical(receipt_path=a.receipt, receipt_pin=a.receipt_sha256,
                                  out=a.out, owner=a.owner, runner_path=launcher)
        print("PHYSICAL_RELEASE_PLAN_ONLY", len(result["physical"]["cases"]), flush=True)
        return
    if not all(x is not None for x in p1):
        p.error("combined preparation requires selection, inventory and registry pins")
    if (a.prior_physical_plan is None) != (a.prior_physical_plan_sha256 is None):
        p.error("prior physical plan and digest required together")
    plans = {pin: Path(path) for path, pin in a.plan}
    require(len(plans) == len(a.plan), "duplicate replacement plan")
    result = prepare(selection_path=a.selection, selection_pin=a.selection_sha256,
        inventory_path=a.inventory, inventory_pin=a.inventory_sha256, original_registry=a.original_registry,
        plan_paths=plans, receipt_path=a.receipt, receipt_pin=a.receipt_sha256, out=a.out,
        owner=a.owner, grant_directory=a.grant_directory,
        runner_path=launcher, rival_runner=BASE / "scripts/p1_frozen_calibration_runner.py",
        physical_plan_path=a.prior_physical_plan, physical_plan_pin=a.prior_physical_plan_sha256)
    print("FRESH_RELEASE_PLAN_ONLY", result["counts"], flush=True)


if __name__ == "__main__":
    main()
