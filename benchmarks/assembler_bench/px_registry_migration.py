"""Additive PX registry/checkpoint activation with receipt-preserving swaps.

One plan binds a staged registry to a single tool activation. The module never
starts a worker: the caller must supply a granted STOP boundary, and the
exclusive global-worker lock is held non-blockingly for the entire swap. Every
proof is verified before the first write; completed arms are admitted only when
an indexed, terminal scheduler receipt exists for them.
"""
import fcntl
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path

from . import exploratory_policy, px_cohort_scheduler as sched
from . import px_execution, px_supervisor

PLAN_SCHEMA = "ivanka.px.registry.migration-plan.v1"
RECEIPT_SCHEMA = "ivanka.px.registry.migration.receipt.v1"
JOURNAL_SCHEMA = "ivanka.px.registry.migration.journal.v1"
LOCK_NAME = ".global-worker.lock"
STOP_NAME = "STOP"
# A cohort arm is only schedulable after a genuine two-cohort pilot. An
# image-pinned tool has build evidence but no pilot, so it is not admitted.
ELIGIBLE = frozenset(("pilot", "benchmarked"))
ACTIVATION_FIELDS = frozenset((
    "status", "image_sha256", "image_evidence", "pilot_evidence",
    "benchmark_evidence"))
IDENTITY_FIELDS = (
    "id", "name", "qualifying", "rationale", "replaces_blocked",
    "source_commit", "source_license", "license_path", "source_repo")
SHA40 = re.compile(r"[a-f0-9]{40}\Z")
SHA64 = re.compile(r"[a-f0-9]{64}\Z")
WINDOW = re.compile(r"[0-9]{8}T[0-9]{6}Z\Z")
ARM_ID = re.compile(r"[a-z0-9-]+-(physical|synthetic)-PX-[RH][0-9]{3}\Z")
PLAN_KEYS = (
    "schema", "window_id", "tool_id", "active_registry", "staged_registry",
    "staged_registry_sha256", "source_commit", "image_receipt_sha256",
    "pilot_receipt_sha256", "handoff_sha256", "new_plan_sha256",
    "active_checkpoint", "checkpoints", "new_completed",
    "case_input_hashes", "owner", "boundary_evidence")


class MigrationError(ValueError):
    """A plan, proof, boundary or receipt check failed before state changed."""


def _digest(path):
    return sched.sha256_file(path)


def _load(path):
    try:
        return json.loads(Path(path).read_bytes())
    except (OSError, ValueError) as exc:
        raise MigrationError("cannot read JSON: " + str(path)) from exc


def _relative(root, name):
    """Resolve a plan-supplied path without allowing escape from the root."""
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise MigrationError("migration path must be root-relative: " + repr(name))
    target = (Path(root) / name).resolve()
    if not target.is_relative_to(Path(root).resolve()):
        raise MigrationError("migration path escapes root: " + name)
    return target


def _provenance(root):
    return Path(root) / "receipts"


def load_plan(root, path):
    """Validate a declarative plan before any registry is read or written."""
    location = Path(path)
    if not location.is_absolute():
        location = Path(root) / location
    plan = _load(location)
    if not isinstance(plan, dict) or any(key not in plan for key in PLAN_KEYS):
        raise MigrationError("incomplete migration plan")
    if (plan["schema"] != PLAN_SCHEMA
            or not WINDOW.fullmatch(str(plan["window_id"]))
            or plan["tool_id"] not in exploratory_policy.EXPERIMENTAL):
        raise MigrationError("unsupported migration plan identity")
    for key in ("staged_registry_sha256", "image_receipt_sha256",
                "pilot_receipt_sha256", "handoff_sha256", "new_plan_sha256"):
        if not isinstance(plan[key], str) or not SHA64.fullmatch(plan[key]):
            raise MigrationError("invalid plan digest: " + key)
    if (not isinstance(plan["source_commit"], str)
            or not SHA40.fullmatch(plan["source_commit"])):
        raise MigrationError("invalid plan source pin")
    checkpoints = plan["checkpoints"]
    if (not isinstance(checkpoints, list) or not checkpoints
            or plan["active_checkpoint"] not in checkpoints
            or len(set(checkpoints)) != len(checkpoints)):
        raise MigrationError("checkpoint list must name the active snapshot once")
    for name in checkpoints:
        _relative(root, name)
    _relative(root, plan["active_registry"])
    _relative(root, plan["staged_registry"])
    completed = plan["new_completed"]
    if (not isinstance(completed, list)
            or any(not isinstance(item, str) or not ARM_ID.fullmatch(item)
                   for item in completed)
            or len(set(completed)) != len(completed)):
        raise MigrationError("new completed arms are not canonical receipt ids")
    owner = plan["owner"]
    if not isinstance(owner, str) or not owner.strip():
        raise MigrationError("migration plan requires explicit ownership")
    boundary = plan["boundary_evidence"]
    if (not isinstance(boundary, dict)
            or boundary.get("kind") != "stopped-service-or-owner"
            or not isinstance(boundary.get("path"), str)):
        raise MigrationError("migration plan requires boundary evidence")
    _relative(root, boundary["path"])
    return plan


def verify_proofs(root, plan):
    """Bind the staged registry to its source, image, pilot and handoff proofs."""
    staged = _relative(root, plan["staged_registry"])
    if _digest(staged) != plan["staged_registry_sha256"]:
        raise MigrationError("staged registry drift")
    try:
        data = exploratory_policy.checked(
            staged, provenance_root=_provenance(root))
    except ValueError as exc:
        raise MigrationError("staged registry fails registry policy: " + str(exc)) from exc
    item = next((x for x in data["candidates"]
                 if x["id"] == plan["tool_id"]), None)
    if item is None:
        raise MigrationError("staged registry lost the activation tool")
    if item["status"] not in ELIGIBLE:
        raise MigrationError("staged tool is not eligible")
    if item["source_commit"] != plan["source_commit"]:
        raise MigrationError("staged source pin differs from plan")
    if "image_sha256" in plan and item["image_sha256"] != plan["image_sha256"]:
        raise MigrationError("staged image pin differs from plan")
    bound = dict(item, adapter_commit=data["adapter_branch_commits"][item["id"]])
    for kind, key in (("image", "image_receipt_sha256"),
                      ("pilot", "pilot_receipt_sha256")):
        evidence = item.get(kind + "_evidence")
        if (not isinstance(evidence, dict)
                or evidence.get("sha256") != plan[key]):
            raise MigrationError(kind + " receipt hash differs from plan")
        if not exploratory_policy.verified_receipt(
                bound, evidence, kind, _provenance(root)):
            raise MigrationError("staged " + kind + " receipt is not source-bound")
    handoff = _relative(root, "handoff/" + plan["tool_id"] + ".json")
    if _digest(handoff) != plan["handoff_sha256"]:
        raise MigrationError("supervisor handoff drift")
    record = _load(handoff)
    if (record.get("image_sha256") != item["image_sha256"]
            or record.get("image_receipt_sha256") != plan["image_receipt_sha256"]
            or record.get("pilot_receipt_sha256") != plan["pilot_receipt_sha256"]):
        raise MigrationError("handoff does not bind the staged proofs")
    if not px_supervisor.verify_handoff(
            root, staged, plan["tool_id"], provenance_root=_provenance(root)):
        raise MigrationError("supervisor handoff is not verified")
    return staged, data


def eligible_tools(data):
    """Eligible arms are the only identities a plan may carry forward."""
    return [item["id"] for item in data["candidates"]
            if exploratory_policy.cohort_eligible(data, item["id"])]


@dataclass(frozen=True)
class _InjectedCase:
    """One read-pair digest pair supplied by an explicitly injected source."""

    alias: str
    cohort: str
    hashes: dict

    @property
    def source_id(self):
        return self.alias

    def input_hashes(self):
        return dict(self.hashes)


class InjectedCaseSource:
    """Test-only source view over explicit case hashes.

    Production ``apply`` never uses this class: it hashes the real frozen
    cohort through ``px_execution.load_cohort()``. Injection exists so tests
    can exercise the planner without the multi-gigabyte read corpus.
    """

    def __init__(self, case_hashes):
        if not isinstance(case_hashes, dict):
            raise MigrationError("case hashes must be an object")
        expected = set()
        for cohort, count, prefix in (
                ("physical", sched.PHYSICAL_COUNT, "R"),
                ("synthetic", sched.SYNTHETIC_COUNT, "H")):
            for position in range(1, count + 1):
                expected.add((cohort, f"PX-{prefix}{position:03d}"))
        self.hashes = {}
        for key, value in case_hashes.items():
            if not isinstance(key, str) or key.count(",") != 1:
                raise MigrationError("invalid case hash key: " + repr(key))
            cohort, alias = key.split(",", 1)
            pair = (cohort, alias)
            if pair not in expected:
                raise MigrationError("case hashes have an unknown case: " + key)
            if (not isinstance(value, dict) or set(value) != {"R1", "R2"}
                    or any(not isinstance(value[field], str)
                           or not SHA64.fullmatch(value[field])
                           for field in ("R1", "R2"))):
                raise MigrationError("case hashes must be exactly R1 and R2: " + key)
            self.hashes[pair] = dict(value)
        if set(self.hashes) != expected:
            raise MigrationError(
                "case hashes are incomplete: "
                + str(len(expected) - len(self.hashes)) + " cases missing")
        self._cases = {cohort: [] for cohort in sched.COHORTS}
        for cohort, alias in sorted(self.hashes):
            self._cases[cohort].append(
                _InjectedCase(alias, cohort, self.hashes[(cohort, alias)]))
        self.validate()

    def validate(self, *, collect_hashes=False):
        coverage = sum(len(cases) for cases in self._cases.values())
        if coverage != sched.PHYSICAL_COUNT + sched.SYNTHETIC_COUNT:
            raise MigrationError("case source coverage changed")
        return ({key: dict(value) for key, value in self.hashes.items()}
                if collect_hashes else None)

    def cases(self, cohort):
        return list(self._cases[cohort])

    def case(self, cohort, alias):
        return next(item for item in self._cases[cohort] if item.alias == alias)


def _receipt_case_hashes(root):
    """Collect case input hashes from indexed receipts; same for all tools."""
    hashes = {}
    for identifier in sched._load_index(root):
        receipt = _load_verified_receipt(root, identifier)
        key = (receipt["cohort"], receipt["alias"])
        value = receipt["input_sha256"]
        if key in hashes and hashes[key] != value:
            raise MigrationError("conflicting receipt case hashes: " + str(key))
        hashes.setdefault(key, value)
    return hashes


def _source_case_hashes(source):
    """Hash every planned case from the real source; never trust plan input."""
    hashes = {cohort + "," + alias: value for (cohort, alias), value
              in source.validate(collect_hashes=True).items()}
    expected = {
        cohort + ",PX-" + prefix + f"{position:03d}"
        for cohort, count, prefix in (
            ("physical", sched.PHYSICAL_COUNT, "R"),
            ("synthetic", sched.SYNTHETIC_COUNT, "H"))
        for position in range(1, count + 1)}
    if set(hashes) != expected:
        raise MigrationError("case source does not cover the canonical cohort")
    return hashes


def expected_plan_digest(root, staged, source, *, provenance_root=None):
    """Recompute the scheduler's stable digest through its own planner.

    Queue ordering, arm identity and the stable digest belong to
    ``px_cohort_scheduler``; this module restates none of them. ``source`` must
    be the real frozen cohort in production, not the plan's own hash claims.
    """
    plan = sched.build_plan(staged, source, root, provenance_root=provenance_root)
    return sched._plan_digest(plan)


def _tool_identity(item, adapter_commit):
    identity = {field: item.get(field) for field in IDENTITY_FIELDS}
    identity["adapter_commit"] = adapter_commit
    identity["image_sha256"] = item.get("image_sha256")
    return identity


_ALLOWED_NONADMITTED_CHANGES = frozenset(
    ("status", "image_sha256", "image_evidence", "pilot_evidence"))


def _failed_pilot(root, item, adapter_commit):
    """Require a source-bound pilot receipt that actually records a failure."""
    bound = dict(item, adapter_commit=adapter_commit)
    evidence = item.get("pilot_evidence")
    if not exploratory_policy.verified_receipt(
            bound, evidence, "pilot", _provenance(root)):
        raise MigrationError(
            "no verified prior pilot for image replacement: " + item["id"])
    receipt = _load(evidence["path"])
    return any(isinstance(receipt.get(cohort), dict)
               and receipt[cohort].get("status") == "failure"
               for cohort in ("physical", "synthetic"))


def _verify_benchmark_current(root, active, item):
    """Refuse a benchmark receipt that no longer describes the live cohort.

    Finalization records the exact active registry and receipt index it
    summarized. Both move as PX work continues: one new terminal receipt (for
    example Unicycler PX-R122's authorized attempt 3 on 2026-12-21) makes the
    published per-sample rows stale even though the old receipt still parses
    and still carries the right tool, image and cohort flag. An activation
    must never publish those stale rows, so the receipt has to bind the
    registry being migrated and the current index. The staged registry itself
    is not the comparison: it carries this tool's new benchmark row.
    """
    if item.get("status") != "benchmarked":
        return
    evidence = item.get("benchmark_evidence")
    if not isinstance(evidence, dict):
        raise MigrationError(
            "benchmarked tool has no benchmark proof: " + item["id"])
    receipt = _load(evidence["path"])
    if receipt.get("registry_sha256") != _digest(active):
        raise MigrationError(
            "benchmark receipt does not bind the active registry: "
            + item["id"])
    try:
        current_index = _digest(sched.index_path(root))
    except OSError as exc:
        raise MigrationError(
            "current receipt index is unavailable: " + item["id"]) from exc
    if receipt.get("receipt_index_sha256") != current_index:
        raise MigrationError(
            "benchmark receipt does not bind the current receipt index: "
            + item["id"])


def verify_additive(root, plan, staged, staged_data):
    """Admit one tool without changing or downgrading any existing arm."""
    active = _relative(root, plan["active_registry"])
    try:
        active_data = exploratory_policy.checked(
            active, provenance_root=_provenance(root))
    except ValueError as exc:
        raise MigrationError("active registry fails registry policy: " + str(exc)) from exc
    for key in ("schema", "qualifying", "policy", "baseline_assemblers",
                "adapter_baseline_commit", "storage_baseline_sha256",
                "blocked_original_candidates"):
        if active_data.get(key) != staged_data.get(key):
            raise MigrationError("registry boundary drift: " + key)
    before = {item["id"]: item for item in active_data["candidates"]}
    after = {item["id"]: item for item in staged_data["candidates"]}
    if set(before) != set(after):
        raise MigrationError("candidate roster was removed or added")
    old_pins = active_data.get("adapter_branch_commits", {})
    new_pins = staged_data.get("adapter_branch_commits", {})
    if not isinstance(new_pins, dict) or set(new_pins) != set(before):
        raise MigrationError("adapter pins do not match roster")
    for name, value in new_pins.items():
        if not isinstance(value, str) or not SHA40.fullmatch(value):
            raise MigrationError("invalid adapter pin: " + name)
    for name in before:
        old, new = before[name], after[name]
        old_admitted = old["status"] in ELIGIBLE
        new_admitted = new["status"] in ELIGIBLE
        changed = {key for key in set(old) | set(new)
                   if old.get(key) != new.get(key)}
        if old_admitted:
            if _tool_identity(old, old_pins.get(name)) != _tool_identity(
                    new, new_pins.get(name)):
                raise MigrationError("previously admitted identity changed: " + name)
            for kind in ("image", "pilot", "benchmark"):
                prior = old.get(kind + "_evidence")
                current = new.get(kind + "_evidence")
                if (isinstance(prior, dict)
                        and prior.get("sha256") != (
                            current.get("sha256") if isinstance(current, dict) else None)):
                    raise MigrationError("previously admitted proof changed: " + name)
            if not new_admitted:
                raise MigrationError("previously admitted arm downgraded: " + name)
            continue
        # A nonadmitted tool may only advance to the plan target, replace an
        # existing image after a genuine failed pilot, or move its adapter pin.
        if changed - _ALLOWED_NONADMITTED_CHANGES:
            raise MigrationError("unvalidated roster change: " + name)
        if "image_evidence" in changed and "image_sha256" not in changed:
            raise MigrationError("image proof changed without an image pin: " + name)
        if "image_sha256" in changed:
            if old.get("image_sha256") is not None and not _failed_pilot(
                    root, old, old_pins.get(name)):
                raise MigrationError(
                    "nonadmitted image replacement requires a failed pilot: " + name)
            if not new_admitted and new["status"] != "image-pinned":
                raise MigrationError("nonadmitted image replacement is not image-pinned: "
                                     + name)
        if "pilot_evidence" in changed and not (
                (new_admitted and name == plan["tool_id"])
                or "image_sha256" in changed):
            raise MigrationError("unvalidated pilot proof change: " + name)
        if new_admitted and name != plan["tool_id"]:
            raise MigrationError("only the plan target may be admitted: " + name)
    target_old = before[plan["tool_id"]]
    target_new = after[plan["tool_id"]]
    if target_new["status"] not in ELIGIBLE:
        raise MigrationError("activation did not admit target: " + plan["tool_id"])
    if target_old["status"] in ELIGIBLE and _tool_identity(
            target_old, old_pins.get(plan["tool_id"])) != _tool_identity(
            target_new, new_pins.get(plan["tool_id"])):
        raise MigrationError("eligible arm identity changed: " + plan["tool_id"])
    _verify_benchmark_current(root, active, target_new)
    return active, active_data


def verify_boundary(root, plan, staged_data):
    """Require the granted STOP window and an idle, unarmed worker baseline."""
    stop = Path(root) / STOP_NAME
    if not stop.is_file():
        raise MigrationError("no STOP boundary sentinel")
    token = plan.get("stop_token")
    if token is not None and stop.read_text().strip() != token.strip():
        raise MigrationError("STOP token does not match the plan")
    if px_execution.checked_baseline(root, staged_data) is None:
        raise MigrationError("worker baseline shows an active arm or a pin drift")
    _boundary_verified(root, plan)


def _checkpoint_snapshots(root, plan):
    snapshots = {}
    for name in plan["checkpoints"]:
        data = _load(_relative(root, name))
        if (data.get("schema") != sched.CHECKPOINT_SCHEMA
                or not isinstance(data.get("completed"), list)
                or any(not isinstance(item, str) for item in data["completed"])):
            raise MigrationError("invalid preserved checkpoint: " + name)
        snapshots[name] = data
    return snapshots


def _receipt_accepted(receipt):
    return sched._receipt_accepted(receipt)


def _expected_arm_identities(staged_data):
    tools = []
    for item in staged_data["candidates"]:
        if not exploratory_policy.cohort_eligible(staged_data, item["id"]):
            continue
        tools.append({
            "tool_id": item["id"],
            "source_commit": item["source_commit"],
            "adapter_commit": staged_data["adapter_branch_commits"][item["id"]],
            "image_sha256": item["image_sha256"],
        })
    expected = {}
    for cohort, count, prefix in (
            ("physical", sched.PHYSICAL_COUNT, "R"),
            ("synthetic", sched.SYNTHETIC_COUNT, "H")):
        for i in range(1, count + 1):
            alias = f"PX-{prefix}{i:03d}"
            for tool in tools:
                ident = dict(tool, cohort=cohort, alias=alias)
                expected[sched.receipt_id(ident)] = ident
    return expected


def _load_verified_receipt(root, identifier):
    try:
        entries = sched._load_index(root)
    except ValueError as exc:
        raise MigrationError("corrupt receipt index") from exc
    if identifier not in entries:
        return None
    receipt_path = Path(root) / "receipts" / (identifier + ".json")
    if not receipt_path.is_file():
        raise MigrationError("missing indexed receipt: " + identifier)
    data = _load(receipt_path)
    arm = {key: data.get(key) for key in (
        "tool_id", "cohort", "alias", "input_sha256", "source_commit",
        "adapter_commit", "image_sha256")}
    try:
        verified = sched.verify_receipt(root, arm)
    except ValueError as exc:
        raise MigrationError("corrupt scheduler receipt: " + identifier) from exc
    if verified is None:
        raise MigrationError("no scheduler receipt for completed arm: " + identifier)
    return verified


def verify_receipts(root, plan, staged_data):
    """Bind every accepted receipt to the staged plan's exact arm identity."""
    expected = _expected_arm_identities(staged_data)
    entries = sched._load_index(root)
    accepted = 0
    for identifier, digest in entries.items():
        receipt = _load_verified_receipt(root, identifier)
        if identifier not in expected:
            raise MigrationError("receipt not in staged plan: " + identifier)
        arm = expected[identifier]
        for key in ("tool_id", "cohort", "alias", "source_commit",
                    "adapter_commit", "image_sha256"):
            if receipt.get(key) != arm[key]:
                raise MigrationError("receipt identity drift: " + identifier)
        input_sha = receipt.get("input_sha256")
        if (not isinstance(input_sha, dict)
                or set(input_sha) < {"R1", "R2"}
                or not SHA64.fullmatch(str(input_sha.get("R1", "")))
                or not SHA64.fullmatch(str(input_sha.get("R2", "")))):
            raise MigrationError("receipt input hashes invalid: " + identifier)
        if not sched.ALIAS.fullmatch(str(receipt.get("alias", ""))):
            raise MigrationError("receipt alias invalid: " + identifier)
        if _receipt_accepted(receipt):
            accepted += 1
    for identifier in plan["new_completed"]:
        receipt = _load_verified_receipt(root, identifier)
        if receipt is None:
            raise MigrationError("no scheduler receipt for completed arm: " + identifier)
        if identifier not in expected:
            raise MigrationError("new completed arm not in plan: " + identifier)
        if receipt.get("tool_id") != plan["tool_id"]:
            raise MigrationError("new completed arm belongs to another tool")
        if not _receipt_accepted(receipt):
            raise MigrationError("new completed arm is not terminal-accepted: " + identifier)
    return accepted


def _checkpoint_bytes(plan_sha256, completed):
    record = {"schema": sched.CHECKPOINT_SCHEMA,
              "plan_sha256": plan_sha256, "completed": sorted(set(completed))}
    return sched._json_bytes(record)


def _supervisor_running(root):
    """A running supervise process can race STOP between arms."""
    root = str(Path(root).resolve())
    proc = Path("/proc")
    if not proc.is_dir():
        return False
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmd = (entry / "cmdline").read_bytes().replace(b"\x00", b" ").decode(
                "utf-8", "ignore")
        except OSError:
            continue
        if ("px_execution" in cmd and "--supervise" in cmd
                and root in cmd):
            return True
    return False


def _boundary_verified(root, plan):
    boundary = plan["boundary_evidence"]
    path = _relative(root, boundary["path"])
    if not path.is_file():
        raise MigrationError("boundary evidence missing")
    data = _load(path)
    if (data.get("window_id") != plan["window_id"]
            or data.get("owner") != plan["owner"]
            or data.get("service_stopped") is not True):
        raise MigrationError("boundary evidence does not prove stopped ownership")
    if _supervisor_running(root):
        raise MigrationError("supervisor still running during boundary")
    return data


def _journal_path(root, plan):
    return Path(root) / "state" / (
        "migration-journal-" + plan["window_id"] + ".json")


def _clear_journal(journal_path):
    """A completed swap has no pending recovery; remove its journal."""
    try:
        Path(journal_path).unlink()
    except FileNotFoundError:
        pass


def _load_recovery(root, plan, plan_sha):
    """Read a partial swap's journal and prove its immutable before-state.

    An interrupted registry or checkpoint write may only be finished against
    the exact plan that started it and the snapshots that journal preserved.
    A stale or forged journal must never authorize a recovery.
    """
    path = _journal_path(root, plan)
    if not path.is_file():
        raise MigrationError("partial migration state has no recovery journal")
    journal = _load(path)
    if (journal.get("schema") != JOURNAL_SCHEMA
            or journal.get("window_id") != plan["window_id"]
            or journal.get("tool_id") != plan["tool_id"]
            or journal.get("plan_sha256") != plan_sha
            or journal.get("staged_registry_sha256")
            != plan["staged_registry_sha256"]
            or journal.get("new_checkpoint_plan_sha256")
            != plan["new_plan_sha256"]):
        raise MigrationError("recovery journal does not match the plan")
    before = journal.get("before")
    if not isinstance(before, dict):
        raise MigrationError("recovery journal lost its before snapshots")
    preserved = (Path(root) / "preserved" / plan["window_id"]).resolve()
    for name in [plan["active_registry"], *plan["checkpoints"]]:
        snapshot = (preserved / name).resolve()
        if (not snapshot.is_relative_to(preserved) or not snapshot.is_file()
                or _digest(snapshot) != before.get(name)):
            raise MigrationError("preserved snapshot drift during recovery: " + name)
    if before.get("active_registry_sha256") != _digest(
            preserved / plan["active_registry"]):
        raise MigrationError("preserved active registry drift during recovery")
    return journal


def _later_advancement(root, plan, staged_sha, receipt):
    """Prove a later additive migration superseded an applied receipt."""
    own = "registry-migration-" + plan["tool_id"] + "-" + plan["window_id"] + ".json"
    for path in (Path(root) / "receipts").glob("registry-migration-*.json"):
        if path.name == own:
            continue
        record = _load(path)
        before = record.get("before")
        if (record.get("schema") == RECEIPT_SCHEMA
                and record.get("tool_id") == plan["tool_id"]
                and record.get("plan_sha256") != receipt.get("plan_sha256")
                and isinstance(before, dict)
                and before.get("active_registry_sha256") == staged_sha):
            return True
    return False


def _plan_sha(root, plan_path):
    location = Path(plan_path)
    if not location.is_absolute():
        location = Path(root) / location
    return _digest(location)


def _write_preserved(root, plan, names):
    preserved = Path(root) / "preserved" / plan["window_id"]
    before = {}
    for name in names:
        source = _relative(root, name)
        blob = source.read_bytes()
        before[name] = _digest(source)
        target = preserved / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            existing = target.read_bytes()
            if existing != blob:
                # A preserved snapshot is immutable evidence; do not overwrite.
                # Recovery uses the saved snapshot, not the mutated active file.
                before[name] = _digest(target)
                continue
        else:
            sched._atomic_write(target, blob)
    return preserved, before


def _restore_from_preserved(root, plan, name):
    preserved = Path(root) / "preserved" / plan["window_id"] / name
    if not preserved.is_file():
        raise MigrationError("missing preserved snapshot: " + name)
    sched._atomic_write(_relative(root, name), preserved.read_bytes())


def apply(root, plan_path, *, source=None):
    """Apply an additive migration atomically with crash-safe recovery.

    The exclusive global-worker lock is held for the whole swap. A journal is
    written before mutating active state so recovery can complete after a swap
    or checkpoint write that happened before the migration receipt was written.
    Production hashes the real frozen cohort; only tests may inject a source.
    """
    root = Path(root).resolve()
    plan = load_plan(root, plan_path)
    plan_sha = _plan_sha(root, plan_path)
    staged_sha = plan["staged_registry_sha256"]
    lock = (root / LOCK_NAME).open("a+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        lock.close()
        raise MigrationError("exclusive global-worker lock is held") from exc
    try:
        staged, staged_data = verify_proofs(root, plan)
        active = _relative(root, plan["active_registry"])
        active_checkpoint = _relative(root, plan["active_checkpoint"])
        active_sha = _digest(active)
        if active_sha != staged_sha:
            verify_additive(root, plan, staged, staged_data)
        if source is None:
            source = px_execution.load_cohort()
        # The plan's hashes are claims, not evidence: hash every real case and
        # require an exact match before the digest can be trusted.
        actual_hashes = _source_case_hashes(source)
        supplied = plan["case_input_hashes"]
        if not isinstance(supplied, dict) or set(supplied) != set(actual_hashes):
            raise MigrationError("plan case hashes do not cover the source cohort")
        for key, value in supplied.items():
            if not isinstance(value, dict) or set(value) != {"R1", "R2"}:
                raise MigrationError("case hashes must be exactly R1 and R2: " + key)
            if value != actual_hashes[key]:
                raise MigrationError("case hash is not source-attested: " + key)
        # Receipts attest a sparse subset; they must agree with the source too.
        for key, value in _receipt_case_hashes(root).items():
            name = key[0] + "," + key[1]
            if name not in actual_hashes:
                raise MigrationError("receipt case is not in the source cohort: " + name)
            if actual_hashes[name] != value:
                raise MigrationError("case input hash drift: " + name)
        scheduler_plan = sched.build_plan(
            staged, source, root, provenance_root=_provenance(root))
        new_digest = sched._plan_digest(scheduler_plan)
        # Only the exact old scheduler digest for these same registry bytes
        # may authorize a no-journal legacy-only upgrade.
        legacy_plan = dict(scheduler_plan)
        legacy_plan.pop("arm_identities", None)
        legacy_digest = sched._plan_digest(legacy_plan)
        if new_digest != plan["new_plan_sha256"]:
            raise MigrationError("new checkpoint plan digest drift")
        receipt_path = root / "receipts" / (
            "registry-migration-" + plan["tool_id"] + "-"
            + plan["window_id"] + ".json")
        journal_path = _journal_path(root, plan)
        cp_data = _load(active_checkpoint)
        partial = (active_sha == staged_sha
                   or cp_data.get("plan_sha256") == new_digest)
        if receipt_path.is_file():
            receipt = _load(receipt_path)
            if (receipt.get("plan_sha256") != plan_sha
                    or receipt.get("schema") != RECEIPT_SCHEMA):
                raise MigrationError("receipt exists but does not match plan")
            state_matches = (
                active_sha == staged_sha
                and cp_data.get("plan_sha256") == new_digest
                and receipt.get("staged_registry_sha256") == staged_sha
                and receipt.get("new_checkpoint_plan_sha256") == new_digest)
            if state_matches or _later_advancement(root, plan, staged_sha, receipt):
                _clear_journal(journal_path)
                return {"status": "already-applied", "receipt": str(receipt_path)}
            # A receipt alone cannot prove the current state came from it.
            _load_recovery(root, plan, plan_sha)
        elif journal_path.is_file():
            # Validate a journal even if interruption preceded the first swap.
            _load_recovery(root, plan, plan_sha)
        elif partial:
            if not (active_sha == staged_sha
                    and cp_data.get("plan_sha256") == legacy_digest
                    and legacy_digest != new_digest):
                raise MigrationError(
                    "partial migration state has no recovery journal")

        verify_boundary(root, plan, staged_data)
        snapshots = _checkpoint_snapshots(root, plan)
        accepted = verify_receipts(root, plan, staged_data)
        completed = sorted(set().union(
            *(set(item["completed"]) for item in snapshots.values()),
            set(plan["new_completed"])))
        for identifier in completed:
            receipt = _load_verified_receipt(root, identifier)
            if not _receipt_accepted(receipt):
                raise MigrationError("completed arm is not terminal-accepted: " + identifier)

        names = [plan["active_registry"], *plan["checkpoints"]]
        preserved, before = _write_preserved(root, plan, names)
        before["active_registry_sha256"] = _digest(
            Path(root) / "preserved" / plan["window_id"] / plan["active_registry"])
        journal = {
            "schema": JOURNAL_SCHEMA,
            "window_id": plan["window_id"], "tool_id": plan["tool_id"],
            "plan_sha256": plan_sha, "staged_registry_sha256": staged_sha,
            "new_checkpoint_plan_sha256": new_digest,
            "previous_checkpoint_plan_sha256": cp_data.get("plan_sha256"),
            "previous_checkpoint_completed": cp_data.get("completed", []),
            "previous_active_registry_sha256": active_sha,
            "before": before,
        }
        sched._atomic_write(journal_path, sched._json_bytes(journal))

        status = "recovered" if active_sha == staged_sha else "applied"
        sched._atomic_write(active, staged.read_bytes())
        sched._atomic_write(
            active_checkpoint, _checkpoint_bytes(new_digest, completed))
        if _digest(active) != staged_sha:
            raise MigrationError("active registry swap did not verify")
        after_cp = _load(active_checkpoint)
        if after_cp.get("plan_sha256") != new_digest or after_cp.get(
                "completed") != completed:
            raise MigrationError("new checkpoint did not verify")
        receipt = {
            "schema": RECEIPT_SCHEMA,
            "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "window_id": plan["window_id"], "tool_id": plan["tool_id"],
            "owner": plan["owner"],
            "plan_sha256": plan_sha,
            "staged_registry_sha256": staged_sha,
            "new_checkpoint_plan_sha256": new_digest,
            "source_commit": plan["source_commit"],
            "image_receipt_sha256": plan["image_receipt_sha256"],
            "pilot_receipt_sha256": plan["pilot_receipt_sha256"],
            "handoff_sha256": plan["handoff_sha256"],
            "boundary_evidence_sha256": _digest(
                _relative(root, plan["boundary_evidence"]["path"])),
            "accepted_arms_derived_from_scheduler_receipts": accepted,
            "new_completed": plan["new_completed"],
            "pilot_arms_marked_complete": bool(plan["new_completed"]),
            "before": before,
            "after": {
                "active_registry_sha256": _digest(active),
                "checkpoint_sha256": _digest(active_checkpoint),
            },
        }
        sched._atomic_write(receipt_path, sched._json_bytes(receipt))
        _clear_journal(journal_path)
        return {"status": status, "receipt": str(receipt_path),
                "receipt_sha256": _digest(receipt_path)}
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
