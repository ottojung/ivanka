"""Read-only triage of outstanding calibrated P1 inputs.

This report ranks candidates for further *review*. It never proves that an
arm is unissued, grants execution authority, adopts a cohort, or substitutes
a published score for an admission witness.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

from benchmarks.assembler_bench import branch_data, version_publication as versions
from . import calibration_execution as calibration
from . import calibration_rival as rivals
from . import p1_admission_inventory as admission
from . import p1_selected_execution as selected
from . import calibration_readback as readback
from .p1_full464_controller import DEFAULT_DATA, input_fingerprint

SCHEMA = "ivanka.p1.remaining-witness-triage.v2"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, pin):
    return versions.pinned(path, pin)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verified_snapshot(commit, repository=None):
    """Verify exact expected signer, root tree and all packed asset digests."""
    require(versions.COMMIT.fullmatch(commit), "invalid snapshot commit")
    if repository is None:
        with tempfile.TemporaryDirectory(prefix="ivanka-witness-snapshot-") as tmp:
            frame = branch_data.Branch(tmp).read(commit)
    else:
        frame = branch_data.read_local_commit(repository, commit)
    assets = branch_data.unpack(frame)
    evidence = json.loads(assets["assembler-evidence.json"])
    return evidence["image_versions"], {"commit": commit, "snapshot_sha256": sha(frame),
        "asset_sha256": {name: sha(raw) for name, raw in assets.items()}}


def outstanding_inputs(selection_doc, inventory, *, selection_pin, plan_path,
                       plan_pin, parent, depth):
    from .p1_overlay_admission_selection import SCHEMA as OVERLAY_SCHEMA
    require(selection_doc["schema"] in (admission.SCHEMA, OVERLAY_SCHEMA)
            and selection_doc["cohort_adopted"] is False
            and selection_doc["p1_pass"] is False
            and selection_doc["all_witnessed"] is False,
            "expected incomplete unadopted selection")
    require(inventory["schema"] == selected.SCHEMA
            and inventory["selection_sha256"] == selection_pin
            and inventory["parent_cohort_sha256"] == selection_doc["parent_cohort_sha256"]
            and inventory["cohort_adopted"] is False
            and inventory["qualification_claim"] is False
            and inventory["all_witnessed"] is False,
            "execution inventory differs from selection")
    rows = selection_doc["rows"]
    require(len(rows) == len({row["parent"] for row in rows}) == 464,
            "selection parent roster differs")
    unresolved = {r["parent"]: r for r in rows if r["status"] == "outstanding"}
    require(unresolved and len(inventory["unresolved_parents"]) == len(unresolved)
            and set(inventory["unresolved_parents"]) == set(unresolved),
            "unresolved parent roster differs")
    cases = [f"{name}-bg{depth}" for name in sorted(unresolved)]
    plan = calibration.load_plan(plan_path, plan_pin, parent, cases)
    require(set(plan["cases"]) == set(cases), "plan case roster differs")
    inputs = {}
    for case, row in plan["cases"].items():
        name = row["parent_id"]
        require(name in unresolved and case == f"{name}-bg{depth}"
                and row["background_target_x"] == depth
                and row["parent_sha256"] == unresolved[name]["parent_sha256"],
                "candidate does not bind unresolved parent")
        fp = input_fingerprint(row["candidate_sha256"])
        require(fp not in inputs, "duplicate candidate input fingerprint")
        inputs[fp] = row
    return inputs


class Observations:
    """Retain exact evidence identity; duplicate publication is not a new arm."""

    def __init__(self, inputs):
        self.inputs = inputs
        self.rows = defaultdict(lambda: defaultdict(dict))
        self.passes = defaultdict(set)

    def add(self, fp, tool, evidence, outcome, origin, image):
        require(versions.HEX.fullmatch(evidence) and versions.HEX.fullmatch(image),
                "invalid observation identity")
        key = (evidence, image)
        row = self.rows[fp][tool].setdefault(key, {"evidence_sha256": evidence,
            "image_identity": image, "outcome": outcome, "origins": []})
        require(row["outcome"] == outcome, "conflicting observation outcome")
        if origin not in row["origins"]:
            row["origins"].append(origin)

    def ingest_versions(self, inventory, origin):
        versions.validate(inventory)
        for v in inventory:
            for row in v["cases"] + v.get("other_attempts", []):
                fp = row["input_sha256"]
                if row["cohort"] == "synthetic" and fp in self.inputs:
                    self.add(fp, v["tool"], row["evidence_sha256"], row["outcome"],
                             origin, v["identity"])

    def ingest_readback(self, report, origin):
        require(report["schema"] == readback.SCHEMA and report["tool"] in admission.WITNESS_ROSTER,
                "unknown calibration readback")
        tool = report["tool"]
        for row in report["records"]:
            require(row["tool"] == tool and row["plan_sha256"] == report["plan_sha256"],
                    "calibration readback identity differs")
            status = row["status"]
            require(status in ("verified", "failed"), "nonterminal calibration record")
            fp = input_fingerprint(row["candidate_sha256"])
            if status == "verified" and row.get("meets_admission") is True:
                require(row["admission"]["pass"] is True, "inconsistent admission record")
                self.passes[tool].add((row["parent"], fp))
            if fp in self.inputs:
                candidate = self.inputs[fp]
                require(row["candidate_sha256"] == candidate["candidate_sha256"],
                        "same-read candidate truth differs")
                self.add(fp, tool, row["terminal_sha256"],
                         "success" if status == "verified" else "failure",
                         origin, row["image"])

    def rank(self, tools, family=None):
        """Heuristic, not a scientific comparison or admission assertion."""
        families = ({family} if family is not None else
                    {r["parent_id"].rsplit("-s", 1)[0] for r in self.inputs.values()})
        pass_counts = {t: len({parent for parent, _ in self.passes[t]
                               if parent.rsplit("-s", 1)[0] in families}) for t in tools}
        stats = {t: Counter(outcome for fp, observations in self.rows.items()
                            if self.inputs[fp]["parent_id"].rsplit("-s", 1)[0] in families
                            for outcome in {r["outcome"] for r in observations.get(t, {}).values()})
                 for t in tools}
        def key(tool):
            count = stats[tool]
            success, failure = count["success"], count["failure"]
            category = 0 if success else (1 if not failure else 2)
            fraction = Fraction(success, success + failure) if success + failure else Fraction(0)
            return (-pass_counts[tool], category, -fraction, -success, tool)
        return sorted(tools, key=key), pass_counts, {t: dict(c) for t, c in stats.items()}

    def triage(self, tools):
        _, passes, stats = self.rank(tools)
        families = {r["parent_id"].rsplit("-s", 1)[0] for r in self.inputs.values()}
        local = {f: self.rank(tools, f) for f in families}
        rows = []
        for fp, candidate in sorted(self.inputs.items(), key=lambda pair: pair[1]["case_id"]):
            known = self.rows[fp]
            family = candidate["parent_id"].rsplit("-s", 1)[0]
            order = local[family][0]
            options = [t for t in order if t not in known]
            rows.append({"case": candidate["case_id"], "parent": candidate["parent_id"],
                "input_sha256": fp, "candidate_manifest_sha256": candidate["candidate_manifest_sha256"],
                "ranking_family": family, "family_retained_pass_counts": local[family][1],
                "family_known_execution_outcomes": local[family][2],
                "known_observations": {t: sorted(observations.values(),
                    key=lambda r: (r["image_identity"], r["evidence_sha256"]))
                    for t, observations in sorted(known.items())},
                "candidate_tools_for_further_review": options,
                "first_review_option": options[0] if options else None,
                "execution_authority": False})
        return rows, passes, stats


def ingest_ready(observations, root):
    """Pin the exact observed ready bytes; never mistake a request for a result."""
    root = Path(root)
    ready = root / "ready"
    require(root.is_absolute() and root.resolve() == root
            and ready.is_dir() and not ready.is_symlink(), "unsafe publication registry")
    pins = {}
    for path in sorted(ready.glob("*.json")):
        require(path.is_file() and not path.is_symlink(), "unsafe ready record")
        req = pinned(root/"requests"/path.name, path.stem)
        require(req["schema"] == versions.REQUEST, "unknown ready request")
        raw = path.read_bytes()
        pin = sha(raw)
        observations.ingest_versions(json.loads(raw), "ready:"+path.stem+":"+pin)
        pins[path.stem] = pin
    return pins


def screen_issuance(rows, images, grant_dir):
    """Optional read-only screen using exactly the launcher's matching rule.

    The captured ledger can change and old batch grants may bind a multi-case
    roster. Absence of a match is never execution authority.
    """
    from scripts.core_parallel_campaign import historical_grants, matching_frozen_grants
    records = list(historical_grants(Path(grant_dir)))
    output = []
    for row in rows:
        blocked = {}
        options = []
        case_pin = sha(json.dumps([row["case"]], sort_keys=True).encode())
        for tool in row["candidate_tools_for_further_review"]:
            if tool in rivals.ORIGINAL_RIVALS:
                identity = images[tool]
                bindings = {"cases_sha256": case_pin, "calibration_rival": {"tool": tool},
                            "image": identity["image_digest"],
                            "source_commit": identity["source_commit"]}
                hits = dict(matching_frozen_grants(records, bindings))
                if hits:
                    blocked[tool] = hits
                    continue
            options.append(tool)
        output.append({**row, "candidate_tools_for_further_review": options,
                       "first_review_option": options[0] if options else None,
                       "prior_single_case_grants": blocked})
    pins = {identity: pin for identity, pin, _ in records}
    return output, {"records": len(records),
                    "ledger_pins_sha256": sha(versions.encode(pins)),
                    "grant_directory": str(grant_dir)}


def verify_images(*, inspect=None):
    from . import p1_bounded_pilot_runner as runner
    env = runner.pinned_inspect_env()
    inspect = inspect or (lambda image, fmt: runner._default_inspect(image, fmt, env=env))
    verified, errors = {}, {}
    for tool in rivals.RIVALS:
        try:
            path, pin = rivals.attestation_identity(tool)
            row = rivals.pinned(path, pin)["images"][tool]
            image = row["local_image_id"] if tool in rivals.PX_TOOLS else row["image_sha256"]
            source = row["source_commit"]
            contract = rivals.verify_rival(tool, image, source, attestation=path,
                                           digest=pin, inspect=inspect)
            require(contract["image_digest"] == image and contract["source_commit"] == source
                    and contract["attestation_sha256"] == pin, "verified image contract differs")
            verified[tool] = contract
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            errors[tool] = type(exc).__name__ + ":" + str(exc)[:180]
    return verified, errors, runner.PINS_V2["storage_conf"]


def build(*, selection_path, selection_pin, inventory_path, inventory_pin,
          original, plan_path, plan_pin, parent, depth, registry, snapshot_commit,
          snapshot_repository=None, grant_directory=None):
    pinned(selection_path, selection_pin)
    selection_doc = selected.selection(selection_path, selection_pin, parent, original)
    inventory = pinned(inventory_path, inventory_pin)
    inputs = outstanding_inputs(selection_doc, inventory, selection_pin=selection_pin,
        plan_path=plan_path, plan_pin=plan_pin, parent=parent, depth=depth)
    observations = Observations(inputs)
    public, snapshot = verified_snapshot(snapshot_commit, snapshot_repository)
    observations.ingest_versions(public, "signed_public:"+snapshot_commit)
    ready_pins = ingest_ready(observations, registry)
    for path, pin in sorted(selection_doc["calibration_readback_sha256"].items()):
        observations.ingest_readback(pinned(path, pin), "retained:"+pin)
    images, errors, store_pin = verify_images()
    rows, passes, stats = observations.triage(images)
    screen = {}
    if grant_directory is not None:
        rows, info = screen_issuance(rows, images, grant_directory)
        screen = {"issuance_screen": info}
    return {"schema": SCHEMA, "observed_utc": time.time(), "snapshot": snapshot, **screen,
        "source_paths": {"selection": str(selection_path), "inventory": str(inventory_path),
                         "original_registry": str(original), "plan": str(plan_path),
                         "parent": str(parent), "publication_registry": str(registry),
                         "snapshot_repository": str(snapshot_repository) if snapshot_repository else None},
        "generator_sha256": sha(Path(__file__).read_bytes()),
        "branch_data_sha256": sha(Path(branch_data.__file__).read_bytes()),
        "selection_sha256": selection_pin, "inventory_sha256": inventory_pin,
        "original_admission_sha256": selection_doc["original_admission_sha256"],
        "plan_sha256": plan_pin, "depth": depth, "storage_conf_sha256": store_pin,
        "ready_sha256_by_request": ready_pins,
        "retained_readback_sha256": selection_doc["calibration_readback_sha256"],
        "live_image_verification": images, "live_image_verification_errors": errors,
        "ranking_scope": {"admission_eligible_tools": sorted(admission.WITNESS_ROSTER),
            "comparator_tools_considered": sorted(rivals.RIVALS),
            "eligible_tools_outside_comparator_scope": sorted(set(admission.WITNESS_ROSTER) - set(rivals.RIVALS))},
        "ranking_method": "per_case_family_retained_pass_then_family_observed_execution_success_v2",
        "retained_same_family_pass_counts": passes, "known_execution_outcomes": stats,
        "rows": rows, "launch_authorized": False, "qualification_claim": False,
        "limitations": [
            "No observation in these sources does not establish never-issued execution.",
            "Retained readback admission counts are planning signals, not new independent scientific readback.",
            "Each row ranks only its own mixture family; pooled counts are descriptive, not ranking inputs.",
            "Published scores and ready records are not admission witnesses.",
            "Live image identities were checked at observation only; recheck before any future launch.",
            "Verify exact prior execution authority and watchdog readiness independently.",
            "Never rerun historical arms solely to recover missing evidence.",
            "Only verified frozen comparators are ranked; a null first option does not exhaust the admission roster."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("selection", "inventory", "plan"):
        p.add_argument("--"+name, type=Path, required=True)
        p.add_argument("--"+name+"-sha256", required=True)
    p.add_argument("--original-registry", type=Path, required=True)
    p.add_argument("--parent", type=Path, default=Path(DEFAULT_DATA))
    p.add_argument("--depth", type=int, required=True)
    p.add_argument("--registry", type=Path, default=versions.DEFAULT)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--snapshot-repository", type=Path)
    p.add_argument("--grant-directory", type=Path,
                   help="read-only captured parallel-grant directory; advisory only")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    report = build(selection_path=a.selection, selection_pin=a.selection_sha256,
        inventory_path=a.inventory, inventory_pin=a.inventory_sha256, original=a.original_registry,
        plan_path=a.plan, plan_pin=a.plan_sha256, parent=a.parent, depth=a.depth,
        registry=a.registry, snapshot_commit=a.snapshot, snapshot_repository=a.snapshot_repository,
        grant_directory=a.grant_directory)
    from fail_closed_guard import resource_pool
    resource_pool._create(a.out, report)
    print("P1_WITNESS_TRIAGE", len(report["rows"]), "verified images",
          len(report["live_image_verification"]), "first options",
          dict(Counter(row["first_review_option"] for row in report["rows"])),
          "sha256", sha(a.out.read_bytes()), flush=True)


if __name__ == "__main__":
    main()
