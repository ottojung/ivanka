"""Render and, only when admitted, execute the bounded PX image canaries.

A canary is plan-only evidence until an exclusive guarded worker window (or
an armed supervisor dispatch) admits it. This module never takes the global
worker lock by itself: execution is delegated to
``exploratory_runtime.launch.operate``, which refuses with
``BlockingIOError`` while the shared pool holds the lock and creates nothing
on that path. The module binds a committed canary plan to its frozen lineage,
selects cases under the same contract a later registry migration verifies (a
prior failed physical case and the first untouched synthetic case) unless a
plan explicitly opts into the deterministic measured-case reuse policy
described below, renders
the exact guarded Podman argv and records the launcher state that an admitted
run returns. A canary receipt is execution evidence, not a
``px_candidate_pilots`` record: registry migration still requires the pilot
records and staging that mechanism verifies.

No registry, lineage, receipt-index or frozen-MiCall state is written here.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
from pathlib import Path

from . import exploratory_policy
from . import px_cohort_scheduler as sched
from .exploratory_runtime import launch, pilot
from .px_execution import TIMER, assert_reference_blind

SCHEMA = re.compile(
    r"ivanka\.exploratory\.frozen-([a-z0-9-]+)-canary\.v1\Z")
COHORTS = ("physical", "synthetic")
ALIAS = re.compile(r"PX-[RH][0-9]{3}\Z")
TAG = re.compile(r"localhost/ivanka-exploratory-([a-z0-9-]+):[A-Za-z0-9._-]+\Z")
SHA64 = re.compile(r"[a-f0-9]{64}\Z")
COMMIT = re.compile(r"[a-f0-9]{40}\Z")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}\Z")
IDENTITY = re.compile(r"[a-z][a-z0-9_]*\Z")
RAM_LIMIT = pilot.RAM_LIMIT
# The first committed canary packet predates the self-describing identity
# list; its schema is the only one allowed to omit lineage_identity_fields.
LEGACY_SCHEMA = "ivanka.exploratory.frozen-unicycler-canary.v1"
LEGACY_IDENTITY_FIELDS = ("spades_core_sha256", "cpp_functions_sha256")
# The default is the replacement contract the registry migration verifies.
# A plan may explicitly opt into deterministic reuse for a tool whose whole
# synthetic cohort is already measured; the choice never consults an outcome.
FIRST_UNTOUCHED = "first_untouched"
CANONICAL_REUSE = "canonical_reuse"
SYNTHETIC_SELECTIONS = (FIRST_UNTOUCHED, CANONICAL_REUSE)


class CanaryError(ValueError):
    """The canary plan, its lineage or the local image store disagree."""


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tool_name(plan):
    """Derive the exploratory tool id from the attested image tag."""
    match = TAG.fullmatch(plan.get("image_tag", ""))
    if match is None:
        raise CanaryError("canary image tag is not a PX exploratory tag")
    return match.group(1)


def _require(condition, message):
    if not condition:
        raise CanaryError(message)


def _schema_tool(plan):
    schema = plan.get("schema")
    match = SCHEMA.fullmatch(schema) if isinstance(schema, str) else None
    if match is None:
        raise CanaryError("unexpected canary schema")
    return match.group(1)


def _identity_fields(plan):
    """The lineage fields this tool's canary must attest, named by the plan.

    A canary binds only the identities that matter for its assembler: SPAdes
    core and Unicycler's shared object for Unicycler, the BBTools script for
    Tadpole. The plan names them so a new tool needs no change here, while the
    first committed Unicycler packet keeps its exact historical shape.
    """
    if plan.get("schema") == LEGACY_SCHEMA:
        return LEGACY_IDENTITY_FIELDS
    fields = plan.get("lineage_identity_fields")
    _require(isinstance(fields, list) and bool(fields),
             "canary declares no lineage identity fields")
    for field in fields:
        _require(isinstance(field, str) and IDENTITY.fullmatch(field),
                 "canary lineage identity field is not a plain name")
    _require(len(set(fields)) == len(fields),
             "canary repeats a lineage identity field")
    return tuple(fields)


def synthetic_selection(plan):
    """The plan's declared synthetic-case policy, defaulting to the contract.

    ``first_untouched`` is the replacement contract a registry migration
    verifies. ``canonical_reuse`` is an explicit, opt-in policy for a fully
    measured tool: the first canonical synthetic case is reused, selected by
    source-identity order alone, never by an outcome, score or truth.
    """
    value = plan.get("synthetic_case_selection", FIRST_UNTOUCHED)
    _require(value in SYNTHETIC_SELECTIONS,
             "canary synthetic case selection is not a known policy")
    return value


def load_plan(path, *, lineage_path):
    """Read one canary plan and bind every identity to its frozen lineage."""
    plan = json.loads(Path(path).read_text())
    lineage = json.loads(Path(lineage_path).read_text())
    _require(_schema_tool(plan) == tool_name(plan),
             "canary schema names a different tool than its image tag")
    _require(plan.get("launcher") == "assembler_bench.exploratory_runtime.cli",
             "canary launcher is not the bounded exploratory CLI")
    _require(plan.get("mode") == "pilot",
             "a canary is a bounded pilot, not a build")
    _require(plan.get("reserve_bytes") == 0,
             "Intent 018: a canary has no available-space reserve gate")
    _require("min_workspace_free_bytes" not in plan,
             "Intent 018: no free-space admission field may return")
    _require(plan.get("qualifying") is False,
             "PX canaries are nonqualifying by construction")
    _require(plan.get("hidden_evidence_free") is True,
             "canary must not consume truth or hidden evidence")
    _require(plan.get("canaries") == {"physical": 1, "synthetic": 1},
             "exactly one canary per cohort is the bounded plan")
    synthetic_selection(plan)
    _require(plan.get("pilot_registry_names_this_image") is False,
             "a canary plan must record that the registry does not name it")
    _require(plan.get("max_sampled_process_tree_rss_bytes") == RAM_LIMIT,
             "canary RSS bound differs from the fixed PX policy")
    for field in ("final_image_id", "final_image_sha256",
                  *_identity_fields(plan)):
        _require(SHA64.fullmatch(plan.get(field) or ""),
                 "canary %s is not a 64-hex identity" % field)
    if lineage.get("donor_image_id") is not None:
        _require(SHA64.fullmatch(plan.get("donor_image_id") or ""),
                 "canary donor_image_id is not a 64-hex identity")
    if (lineage.get("attested_build") or {}).get("donor_image_sha256") is not None:
        _require(DIGEST.fullmatch(plan.get("donor_image_sha256") or ""),
                 "canary donor_image_sha256 is not a sha256 digest")
    _require(isinstance(plan.get("max_wall_seconds"), int)
             and plan["max_wall_seconds"] > 0, "invalid canary wall bound")
    _require(plan.get("forbidden_cidfile_prefix") == "--cidfile",
             "the launcher must own the CID file")
    _require(isinstance(plan.get("forbidden_podman_flags"), list)
             and set(pilot.FORBIDDEN) <= set(plan["forbidden_podman_flags"]),
             "canary does not forbid every unguarded Podman flag")
    _require(set(plan.get("required_native_flags") or ()) ==
             {"--cidfile", "--memory=%d" % RAM_LIMIT, "--network=none"},
             "canary does not require exactly the launcher-injected flags")
    _bind_lineage(plan, lineage)
    return plan


def _bind_lineage(plan, lineage):
    attested = lineage.get("attested_build") or {}
    _require(plan.get("image_tag") == attested.get("final_image_tag"),
             "canary image tag drifted from the lineage")
    _require(plan["final_image_sha256"] == lineage.get("final_image_sha256"),
             "canary final image digest drifted from the lineage")
    _require(plan["final_image_id"] == attested.get("final_image_id"),
             "canary final image id drifted from the lineage")
    for field in _identity_fields(plan):
        _require(plan[field] == lineage.get(field),
                 "canary %s drifted from the lineage" % field)
    if plan.get("donor_image_id") is not None or \
            lineage.get("donor_image_id") is not None:
        _require(plan.get("donor_image_id") == lineage.get("donor_image_id"),
                 "canary donor_image_id drifted from the lineage")
    if plan.get("donor_image_sha256") is not None or \
            attested.get("donor_image_sha256") is not None:
        _require(plan.get("donor_image_sha256") ==
                 attested.get("donor_image_sha256"),
                 "canary donor digest drifted from the lineage")
    _require(plan.get("lineage_commit") == lineage.get("adapter_commit"),
             "canary names a different adapter commit")
    if plan.get("donor_evidence_commit") is not None or \
            lineage.get("donor_evidence_commit") is not None:
        _require(plan.get("donor_evidence_commit") ==
                 lineage.get("donor_evidence_commit"),
                 "canary names different donor evidence")
    if plan.get("schema") == LEGACY_SCHEMA:
        _require(all(plan.get(field) is not None for field in (
            "donor_image_id", "donor_image_sha256",
            "donor_evidence_commit")),
            "the Unicycler canary must bind its donor identities")


def select_cases(source, *, root, tool, prior_image, source_commit,
                 adapter_commit, synthetic_selection=FIRST_UNTOUCHED):
    """Select the two canary cases under the declared synthetic policy.

    The physical canary is the first canonical case with a verifiable *failed*
    receipt on the image, source and adapter being replaced, bound to that
    case's exact read-pair hashes. Under the default replacement contract the
    synthetic canary is the first canonical case with no receipt and no
    attempt record at all, so the "first untouched" claim is true when it is
    recorded. Under the explicit ``canonical_reuse`` policy the first
    canonical synthetic case already measured for the tool is reused instead;
    that policy exists only for a fully measured tool and records the prior
    receipt rather than pretending the case is untouched.

    ``CohortSource`` stores cases in sorted source-identity order and assigns
    canonical one-based aliases in that same order, so iteration is never
    ordered by score, truth or prior outcome.
    """
    _require(synthetic_selection in SYNTHETIC_SELECTIONS,
             "canary synthetic case selection is not a known policy")
    selected = {}
    for cohort in COHORTS:
        cases = source.cases(cohort)
        _require(bool(cases), "frozen %s cohort is empty" % cohort)
        if cohort == "physical":
            case = _prior_failure_case(cases, root, tool, prior_image,
                                       source_commit, adapter_commit)
        elif synthetic_selection == CANONICAL_REUSE:
            case, _prior = _measured_case(cases, root, tool)
        else:
            case = _untouched_case(cases, root, tool)
        _require(case.cohort == cohort and ALIAS.fullmatch(case.alias),
                 "selected %s case is not a canonical PX case" % cohort)
        selected[cohort] = case
    return selected


def _arm(root, tool, case):
    return sched.arm_from_receipt(
        root, sched.receipt_id(dict(tool_id=tool, cohort=case.cohort,
                                    alias=case.alias)))


def _prior_failure_case(cases, root, tool, prior_image, source_commit,
                        adapter_commit):
    for case in cases:
        arm = _arm(root, tool, case)
        if arm is None:
            continue
        try:
            receipt = sched.verify_receipt(root, arm)
        except Exception:
            # An unproven retry history is not a usable prior observation.
            continue
        if (isinstance(receipt, dict)
                and receipt.get("outcome") == "failure"
                and receipt.get("image_sha256") == prior_image
                and receipt.get("source_commit") == source_commit
                and receipt.get("adapter_commit") == adapter_commit
                and receipt.get("input_sha256") == case.input_hashes()):
            return case
    raise CanaryError("no verifiable prior physical failure for " + tool)


def _attempts(root, tool, case):
    receipts = Path(root) / "receipts"
    stem = "%s-%s-%s" % (tool, case.cohort, case.alias)
    return (receipts / (stem + ".json"),
            receipts / "attempts" / stem)


def _receipt_index(root):
    """The canonical receipt index, required before a case is called untouched.

    ``px_cohort_scheduler._load_index`` treats a missing index as an empty
    history for historical pools. That is not safe for selection: when the
    receipts tree is unavailable (a lost or binned store), every case would
    look untouched and the recorded "first untouched" reason would be false.
    """
    path = sched.index_path(root)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise CanaryError("PX receipt index is unavailable; cannot prove a "
                          "case untouched") from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise CanaryError("PX receipt index is invalid; cannot prove a case "
                          "untouched") from exc
    if (not isinstance(data, dict)
            or data.get("schema") != sched.INDEX_SCHEMA
            or not isinstance(data.get("entries"), dict)):
        raise CanaryError("PX receipt index is invalid; cannot prove a case "
                          "untouched")
    return data["entries"]


def _untouched_case(cases, root, tool):
    entries = _receipt_index(root)
    for case in cases:
        identifier = sched.receipt_id(dict(tool_id=tool, cohort=case.cohort,
                                          alias=case.alias))
        receipt, attempts = _attempts(root, tool, case)
        if (identifier not in entries
                and not receipt.exists() and not receipt.is_symlink()
                and not any(attempts.parent.glob(
                    attempts.name + ".attempt-*.json"))):
            return case
    raise CanaryError("no untouched synthetic case for " + tool)


def _prior_measurement(root, tool, case, entries):
    """The recorded prior measurement of one case, or None when unmeasured.

    The canonical index is the history of record. When it names the case but
    the receipt file is gone, the measurement is still real and its outcome is
    honestly unavailable. When the receipt is readable it must match the index
    digest, and its outcome and image are recorded for the reuse rationale.
    """
    identifier = sched.receipt_id(dict(tool_id=tool, cohort=case.cohort,
                                      alias=case.alias))
    receipt, attempts = _attempts(root, tool, case)
    indexed = entries.get(identifier)
    if indexed is None and not receipt.is_file():
        return None
    record = {
        "prior_receipt_sha256": indexed,
        "prior_receipt_outcome": None,
        "prior_image_sha256": None,
        "prior_attempts": sorted(path.name for path in attempts.parent.glob(
            attempts.name + ".attempt-*.json")),
    }
    if receipt.is_file() and not receipt.is_symlink():
        raw = receipt.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if indexed is not None:
            _require(digest == indexed, "measured synthetic receipt changed")
        record["prior_receipt_sha256"] = indexed or digest
        data = json.loads(raw)
        record["prior_receipt_outcome"] = data.get("outcome")
        record["prior_image_sha256"] = data.get("image_sha256")
    return record


def _measured_case(cases, root, tool):
    """The first canonical case already measured for the tool, with its prior.

    Selection is by source-identity order alone: no outcome, score, truth or
    attempt count participates. This is only reachable through an explicit
    plan policy, never by default.
    """
    entries = _receipt_index(root)
    for case in cases:
        prior = _prior_measurement(root, tool, case, entries)
        if prior is not None:
            return case, prior
    raise CanaryError("no measured synthetic case for " + tool)


def selection_evidence(selected, *, root, tool, prior_image,
                       synthetic_selection=FIRST_UNTOUCHED):
    """The recorded reason for each selected case, never inferred later.

    The physical receipt is verified again here instead of trusting the
    earlier selection: if a concurrent retry changed it, this fails closed
    rather than naming a receipt that no longer records the failed attempt.
    """
    _require(synthetic_selection in SYNTHETIC_SELECTIONS,
             "canary synthetic case selection is not a known policy")
    entries = (_receipt_index(root)
               if synthetic_selection == CANONICAL_REUSE else None)
    evidence = {}
    for cohort, case in selected.items():
        receipt, _ = _attempts(root, tool, case)
        record = {"alias": case.alias, "source_id": case.source_id,
                  "selection": "first_untouched_synthetic",
                  "original_failed_receipt_sha256": None,
                  "original_image_sha256": None}
        if cohort == "physical":
            arm = _arm(root, tool, case)
            _require(arm is not None, "selected physical case has no arm")
            verified = sched.verify_receipt(root, arm)
            _require(isinstance(verified, dict)
                     and verified.get("outcome") == "failure"
                     and verified.get("image_sha256") == prior_image,
                     "prior physical receipt changed before evidence was "
                     "recorded")
            record["selection"] = "prior_failed_physical"
            record["original_failed_receipt_sha256"] = sched.sha256_file(receipt)
            record["original_image_sha256"] = verified["image_sha256"]
        elif synthetic_selection == CANONICAL_REUSE:
            prior = _prior_measurement(root, tool, case, entries)
            _require(prior is not None,
                     "reused synthetic case is not measured")
            record["selection"] = "reused_measured_synthetic"
            record.update(prior)
        evidence[cohort] = record
    return evidence


def _forbidden(token, flags):
    return any(str(token) == flag or str(token).startswith(flag + "=")
               for flag in flags)


def render(plan, case, results_dir, *, container_name=None, cpus=2,
           timer=TIMER):
    """Build the exact raw Podman argv the bounded launcher will guard."""
    tool = tool_name(plan)
    name = container_name or ("px-" + tool + "-" + secrets.token_hex(8))
    reads = Path(case.r1).resolve().parent
    _require(reads == Path(case.r2).resolve().parent,
             "paired reads must share one read-only mount")
    results = Path(results_dir).resolve()
    _require(results.is_dir(), "results directory must exist before rendering")
    argv = [
        "podman", "run", "--rm", "--pull=never", "--userns=host",
        "--cpus=%d" % cpus,
        "--name", name, "--timeout", str(plan["max_wall_seconds"]),
        "-v", "%s:/reads:ro" % reads,
        "-v", "%s:/results:rw" % results,
        "-v", "%s:/ivanka-timer.py:ro" % Path(timer).resolve(),
        "--entrypoint", "/opt/venv/bin/python", plan["final_image_id"],
        "/ivanka-timer.py", "/results/timing.json",
        "micall", "analyze", "sample",
        "/reads/" + Path(case.r1).name, "/reads/" + Path(case.r2).name,
        "/results", "--denovo", "--keep_scratch", "--all_projects",
    ]
    _assert_guarded(plan, argv)
    return argv


def _assert_guarded(plan, argv):
    _require(argv[:2] == ["podman", "run"], "canary is not a foreground run")
    _require(argv.count("--rm") == 1, "raw canary keeps exactly one --rm")
    _require(not any(token in ("--detach", "-d") for token in argv),
             "detached canaries are inadmissible")
    forbidden = list(plan["forbidden_podman_flags"])
    _require(not any(_forbidden(token, forbidden) for token in argv[2:]),
             "raw canary carries a flag the launcher must own")
    _require(not any(_forbidden(token, [plan["forbidden_cidfile_prefix"]])
                     for token in argv[2:]),
             "raw canary carries a CID file")
    _require(not any(token in argv for token in plan["required_native_flags"]),
             "launcher-injected flags must not be predeclared")
    _require(argv.count(plan["final_image_id"]) == 1,
             "the attested image id must appear exactly once")
    assert_reference_blind(argv)


def _inspect_identity(podman, image, environment, timeout, role):
    """One read-only local-store inspect; ``role`` names the failed identity."""
    try:
        result = subprocess.run(
            [podman, "image", "inspect", "--format", "{{.Id}} {{.Digest}}",
             image],
            env=environment, check=True, text=True, capture_output=True,
            timeout=timeout)
    except subprocess.SubprocessError as exc:
        detail = (getattr(exc, "stderr", None) or getattr(exc, "stdout", None)
                  or str(exc)).strip().splitlines()
        raise CanaryError(role + " image is not inspectable in the pinned "
                          "store" + (": " + detail[0] if detail else "")) from exc
    fields = result.stdout.split()
    _require(len(fields) == 2, "image inspect did not return id and digest")
    return fields


def image_identity(plan, storage_conf, *, podman="podman", env=None,
                   timeout=60):
    """Read-only local-store identity check; never starts a container.

    Every image the plan binds is verified: the attested final image and, when
    the lineage attests one, its donor. A donor-only loss is a lineage loss
    even while the final image still runs, so it must not pass silently.
    """
    environment = {**(env or os.environ),
                   "CONTAINERS_STORAGE_CONF": str(Path(storage_conf).resolve())}
    fields = _inspect_identity(podman, plan["final_image_id"], environment,
                               timeout, "attested")
    _require(fields[0] == plan["final_image_id"],
             "local image id differs from the canary plan")
    _require(fields[1] == "sha256:" + plan["final_image_sha256"],
             "local image digest differs from the canary plan")
    identity = {"image_id": fields[0], "image_digest": fields[1]}
    donor = plan.get("donor_image_id")
    if donor is not None:
        donor_fields = _inspect_identity(podman, donor, environment, timeout,
                                         "attested donor")
        _require(donor_fields[0] == donor,
                 "local donor image id differs from the canary plan")
        if plan.get("donor_image_sha256") is not None:
            _require(donor_fields[1] == plan["donor_image_sha256"],
                     "local donor image digest differs from the canary plan")
        identity["donor_image_id"] = donor_fields[0]
        identity["donor_image_digest"] = donor_fields[1]
    return identity


def admission(plan, registry, baseline, source, results_root, *,
              lineage_path, operate=launch.operate, container_names=None,
              timer=TIMER):
    """Run the planned canaries through the bounded launcher.

    Case selection follows the later registry-migration contract using the
    live pool root and the image, source and adapter currently pinned for the
    tool. The launcher owns the exclusive worker lock and every guard. A
    refusal (for example while the shared pool holds the lock) happens before
    any CID file, lease, claim, container or receipt is created. The pair of
    canary records is written only after both launcher states report
    ``finished``, so a failed or refused run leaves no canary receipt behind.
    Each receipt is created exclusively: the pre-run check is advisory, but a
    concurrent admission can never replace existing evidence.
    The records are canary evidence, not pilot-registry records.
    """
    _require(plan.get("pilot_registry_names_this_image") is False,
             "a canary plan must record that the registry does not name it")
    _bind_lineage(plan, json.loads(Path(lineage_path).read_text()))
    tool = tool_name(plan)
    policy = synthetic_selection(plan)
    root = Path(json.loads(Path(baseline).read_text())["root"])
    prior_image, source_commit, adapter_commit = _prior_binding(
        registry, tool, canary_image=plan["final_image_sha256"])
    _require_fresh_receipts(results_root)
    cases = select_cases(source, root=root, tool=tool,
                         prior_image=prior_image,
                         source_commit=source_commit,
                         adapter_commit=adapter_commit,
                         synthetic_selection=policy)
    rationale = selection_evidence(cases, root=root, tool=tool,
                                   prior_image=prior_image,
                                   synthetic_selection=policy)
    pending = []
    for cohort in COHORTS:
        if cohort == "synthetic":
            # The physical canary may run for the whole wall bound, so the
            # synthetic case chosen up front may be touched meanwhile.
            # Re-select immediately before the run: the recorded reason must
            # describe the case actually executed.
            if policy == CANONICAL_REUSE:
                cases[cohort], _prior = _measured_case(
                    source.cases(cohort), root, tool)
            else:
                cases[cohort] = _untouched_case(
                    source.cases(cohort), root, tool)
            rationale = dict(rationale)
            rationale[cohort] = selection_evidence(
                {cohort: cases[cohort]}, root=root, tool=tool,
                prior_image=prior_image,
                synthetic_selection=policy)[cohort]
        results = Path(results_root) / ("results-" + cohort)
        results.mkdir(parents=True, exist_ok=True)
        argv = render(plan, cases[cohort], results,
                      container_name=(container_names or {}).get(cohort),
                      timer=timer)
        state = operate(registry, baseline, tool, "pilot", argv, 0)
        _require(isinstance(state, dict)
                 and state.get("status") == "finished",
                 "%s canary did not finish" % cohort)
        hashes = cases[cohort].input_hashes()
        evidence = rationale[cohort]
        record = {
            "schema": "ivanka.px.canary-receipt.v1",
            "cohort": cohort,
            "alias": cases[cohort].alias,
            "source_id": cases[cohort].source_id,
            "read_sha256": hashes,
            "source_input_sha256": hashlib.sha256(json.dumps(
                hashes, sort_keys=True).encode()).hexdigest(),
            "selection": evidence["selection"],
            "selection_evidence": evidence,
            "original_failed_receipt_sha256":
                evidence["original_failed_receipt_sha256"],
            "original_image_sha256": evidence["original_image_sha256"],
            "image_id": plan["final_image_id"],
            "image_digest": "sha256:" + plan["final_image_sha256"],
            "plan_sha256": _sha256_of(plan),
            "argv": argv,
            "raw_argv_sha256": hashlib.sha256(
                repr(argv).encode()).hexdigest(),
            "launcher_state": state,
            "pilot_registry_compatible": False,
            "qualifying": False,
            "grants_promotion": False,
        }
        pending.append((results / "canary-receipt.json", record))
    receipts = {}
    for record in _write_receipts(pending):
        receipts[record["cohort"]] = record
    return receipts


def _receipt_path(results_root, cohort):
    return Path(results_root) / ("results-" + cohort) / "canary-receipt.json"


def _require_fresh_receipts(results_root):
    for cohort in COHORTS:
        receipt = _receipt_path(results_root, cohort)
        _require(not receipt.exists() and not receipt.is_symlink(),
                 "refusing to overwrite existing canary receipt: "
                 + str(receipt))


def _write_receipts(pending):
    """Publish every receipt atomically, never replacing existing bytes.

    Each record is written and fsynced to a private temporary file in the
    destination directory, then hard-linked to its final name. The link is
    the exclusive create: an existing receipt or a racing writer makes it
    fail, and a crash can leave only a temporary file, never a truncated
    receipt at the final path.
    """
    prepared = []
    published = []
    complete = False
    try:
        for path, record in pending:
            temp = path.with_name(path.name + ".tmp-"
                                  + secrets.token_hex(8))
            fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                         | os.O_NOFOLLOW, 0o644)
            prepared.append((temp, path))
            try:
                handle = os.fdopen(fd, "wb")
            except BaseException:
                os.close(fd)
                raise
            with handle:
                handle.write((json.dumps(record, indent=2, sort_keys=True)
                              + "\n").encode())
                handle.flush()
                os.fsync(handle.fileno())
        for temp, path in prepared:
            try:
                os.link(temp, path, follow_symlinks=False)
            except FileExistsError as exc:
                raise CanaryError("refusing to overwrite existing canary "
                                  "receipt: " + str(path)) from exc
            published.append(path)
        complete = True
        return [record for _path, record in pending]
    except OSError as exc:
        raise CanaryError("canary receipt write failed: " + str(exc)) from exc
    finally:
        for temp, _path in prepared:
            try:
                temp.unlink()
            except OSError:
                pass
        if not complete:
            for path in published:
                try:
                    path.unlink()
                except OSError:
                    pass


def _prior_binding(registry, tool, *, canary_image=None):
    data = exploratory_policy.checked(registry)
    row = next((item for item in data["candidates"]
                if item["id"] == tool), None)
    _require(row is not None, "tool is not in the live pilot registry")
    image = row.get("image_sha256") or ""
    source_commit = row.get("source_commit") or ""
    adapter_commit = (data.get("adapter_branch_commits") or {}).get(tool) or ""
    _require(SHA64.fullmatch(image), "live registry image is not a 64-hex digest")
    _require(COMMIT.fullmatch(source_commit),
             "live registry source commit is not a 40-hex commit")
    _require(COMMIT.fullmatch(adapter_commit),
             "live registry adapter commit is not a 40-hex commit")
    if canary_image is not None:
        _require(all(item.get("image_sha256") != canary_image
                     for item in data["candidates"]),
                 "the live pilot registry already names the canary image")
    return image, source_commit, adapter_commit


def _sha256_of(plan):
    canonical = json.dumps(plan, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="validate the plan, lineage and cases")
    check.add_argument("--plan", type=Path, required=True)
    check.add_argument("--lineage", type=Path, required=True)
    check.add_argument("--storage-conf", type=Path)
    check.add_argument("--root", type=Path, required=True,
                       help="live pool root for contract case selection")
    check.add_argument("--registry", type=Path, required=True,
                       help="live pilot registry naming the image to replace")
    run = sub.add_parser("run", help="execute through the bounded launcher")
    run.add_argument("--plan", type=Path, required=True)
    run.add_argument("--lineage", type=Path, required=True)
    run.add_argument("--registry", type=Path, required=True)
    run.add_argument("--baseline", type=Path, required=True)
    run.add_argument("--results", type=Path, required=True)
    run.add_argument("--storage-conf", type=Path)
    args = parser.parse_args(argv)
    plan = load_plan(args.plan, lineage_path=args.lineage)
    identity = None
    if args.storage_conf is not None:
        identity = image_identity(plan, args.storage_conf)
    if args.command == "check":
        from .px_execution import load_cohort
        policy = synthetic_selection(plan)
        prior_image, source_commit, adapter_commit = _prior_binding(
            args.registry, tool_name(plan),
            canary_image=plan["final_image_sha256"])
        cases = select_cases(load_cohort(), root=args.root,
                             tool=tool_name(plan), prior_image=prior_image,
                             source_commit=source_commit,
                             adapter_commit=adapter_commit,
                             synthetic_selection=policy)
        rationale = selection_evidence(cases, root=args.root,
                                       tool=tool_name(plan),
                                       prior_image=prior_image,
                                       synthetic_selection=policy)
        report = {"tool": tool_name(plan), "image": identity,
                  "synthetic_case_selection": policy,
                  "cases": {cohort: case.public()
                            for cohort, case in cases.items()},
                  "case_selection": rationale,
                  "admissible": False,
                  "remaining_admission": plan.get("remaining_admission")}
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    from .px_execution import load_cohort
    receipts = admission(plan, args.registry, args.baseline,
                         load_cohort(), args.results,
                         lineage_path=args.lineage)
    print(json.dumps({cohort: receipt["launcher_state"]["status"]
                      for cohort, receipt in receipts.items()},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
