"""Bounded, fail-closed artifact retention for PX cohorts.

Receipts, final MAX outputs, results, diagnostics and their SHA-256 sidecars are
protected and never removed. Disposable scratch and known disposable scratch
archives may be reclaimed only after diagnostics are complete, final MAX is
preserved outside scratch, and hashes are revalidated immediately before
deletion. Proven-dead terminal failures without a measured output retain
their receipt and launcher logs, not a failed assembly working tree.
Infrastructure stops with unproven teardown preserve scratch until reconciled. Storage is accounted from real
measurements, never from an invented project ceiling; measured usage is never
a licence to discard evidence.
Lossless table compression is inherited from the common ``terminal_retire``
policy through the sealed, dead-container ``retire_finished_arm`` path only;
receipt-only bulk reclaim has no seal or liveness proof and never compresses.
"""
import fcntl
import json
import os
import shutil
import subprocess
from pathlib import Path

from benchmarks.retained_artifacts import (
    _promotion_plan, attempt_seal_name, native_artifacts, promote_finals,
    remove_visuals, seal_terminal_evidence, sealed_document, terminal_retire)

from . import exploratory_space
from . import px_cohort_scheduler as sched

SCHEMA = "ivanka.px.retention.plan.v1"
DISPOSABLE_DIRS = frozenset(("scratch", "tmp"))
# Post-measurement MiCall scratch archives are disposable only after final MAX
# and complete diagnostics are preserved; they are never removed before that.
DISPOSABLE_FILES = frozenset(("scratch.tar.gz", "scratch.tgz"))
DIAGNOSTICS_SCHEMA = "ivanka.px.diagnostics.v3"
METRICS = ("final_max", "canonical_micall", "exact_coverage")


def arm_output_dir(root, arm):
    """The per-arm results mount used by the supervised runner."""
    return Path(root) / "outputs" / (arm["tool_id"] + "-" + arm["alias"])


def is_infrastructure(receipt):
    """Distinguish infrastructure disk failures from assembler outcomes."""
    return (isinstance(receipt, dict)
            and receipt.get("outcome") == "failure"
            and receipt.get("failure_reason") in sched.INFRASTRUCTURE_FAILURE_REASONS)


def _verified_json(path):
    target = Path(path)
    sidecar = Path(str(target) + ".sha256")
    if not target.is_file() or not sidecar.is_file():
        return None
    digest = sched.sha256_file(target)
    if sidecar.read_text().strip() != digest:
        raise ValueError("attested record hash mismatch: " + str(target))
    return json.loads(target.read_bytes())


def diagnostics_complete(record):
    """Complete means every metric is extracted or explicitly unavailable."""
    if not isinstance(record, dict) or record.get("schema") != DIAGNOSTICS_SCHEMA:
        return False
    metrics = record.get("metrics")
    if not isinstance(metrics, dict) or set(metrics) != set(METRICS):
        return False
    for name in METRICS:
        metric = metrics.get(name)
        if not isinstance(metric, dict):
            return False
        status = metric.get("status")
        reason = metric.get("unavailable_reason")
        if status == "unavailable":
            if not isinstance(reason, str) or not reason:
                return False
        elif status == "extracted":
            if reason is not None or "values" not in metric:
                return False
        else:
            return False
    return True


def promote_final_max(root, arm, receipt):
    """Keep a verified final MAX outside scratch before scratch can be removed."""
    output_dir = arm_output_dir(root, arm)
    target = output_dir / sched.MAX_ARTIFACT
    if (target.is_file()
            and sched.sha256_file(target) == receipt["output_sha256"]):
        return target
    if target.exists():
        raise ValueError("final MAX artifact changed since receipt")
    source = output_dir / "scratch" / sched.MAX_ARTIFACT
    if (not source.is_file()
            or sched.sha256_file(source) != receipt["output_sha256"]):
        raise ValueError("no verified final MAX to preserve before retention")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name("." + target.name + ".retention.part")
    shutil.copyfile(source, temporary)
    if sched.sha256_file(temporary) != receipt["output_sha256"]:
        temporary.unlink(missing_ok=True)
        raise ValueError("final MAX copy failed hash verification")
    temporary.replace(target)
    return target


def reclaimable_receipt(root, arm):
    """Return receipt only when complete diagnostics justify disposal."""
    receipt = sched.verify_receipt(root, arm)
    if receipt is None:
        raise ValueError("retention requires a verified terminal receipt")
    if receipt["outcome"] != "success" or is_infrastructure(receipt):
        return None  # Preserve failed and infrastructure attempts intact.
    promote_final_max(root, arm, receipt)
    ident = sched.receipt_id(arm)
    results = _verified_json(Path(root) / "results" / (ident + "-results.json"))
    diagnostics = _verified_json(Path(root) / "diagnostics" / (ident + ".json"))
    if results is None or diagnostics is None:
        raise ValueError("diagnostics and results must be attested before retention")
    if not diagnostics_complete(diagnostics):
        raise ValueError("diagnostics are not complete enough for retention")
    if diagnostics.get("output_sha256") != receipt["output_sha256"]:
        raise ValueError("diagnostics are not bound to the terminal output")
    return receipt


def _observed_dead(root, cid):
    """Recheck the exact reaped CID in the dedicated store, never kill anything."""
    from .exploratory_runtime import pilot
    if Path(root).resolve() != pilot.ROOT:
        return False
    env = {**os.environ, "CONTAINERS_STORAGE_CONF": str(pilot.ROOT / "storage.conf")}
    try:
        graph = pilot.command(["podman", "info", "--format", "{{.Store.GraphRoot}}"], env)
        if graph != pilot.STORE:
            return False
        listed = pilot.command(["podman", "ps", "-a", "--no-trunc",
                                "--format", "{{.ID}}"], env)
        return cid not in listed.splitlines()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return False


def arm_store_containers(root, arm):
    """Exact containers in the pinned store that mount this arm's output.

    The supervised runner bind-mounts the canonical per-arm output directory
    at ``/results``, so a container belonging to this arm carries that exact
    source path. Other arms, even of the same assembler, mount other
    directories. Return None when the store or its inventory cannot be
    queried authoritatively; otherwise return the sorted matching IDs.
    """
    from benchmarks.clean_run import SharedStore
    try:
        root = Path(root).resolve()
        store = SharedStore(root)
        ids = sorted(store._fresh_listing())
        env = {k: v for k, v in os.environ.items()
               if not k.startswith("CONTAINERS_")}
        env["CONTAINERS_STORAGE_CONF"] = str(root / "storage.conf")
        output = arm_output_dir(root, arm).resolve()
        matches = []
        for offset in range(0, len(ids), 100):
            chunk = ids[offset:offset + 100]
            raw = subprocess.run(["podman", "inspect", *chunk], env=env,
                                 check=True, capture_output=True, text=True,
                                 timeout=45).stdout
            info = json.loads(raw)
            if (not isinstance(info, list) or len(info) != len(chunk)
                    or any(not isinstance(item, dict) for item in info)
                    or {item.get("Id") for item in info} != set(chunk)):
                return None
            for item in info:
                mounts = item.get("Mounts")
                if not isinstance(mounts, list):
                    return None
                for mount in mounts:
                    source = mount.get("Source") if isinstance(mount, dict) else None
                    if not isinstance(source, str) or not source.startswith("/"):
                        return None
                    if Path(source).resolve() == output:
                        matches.append(item["Id"])
                        break
        return sorted(matches)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError,
            json.JSONDecodeError):
        return None


def superseded_seal_attempt(root, arm, attempt, document):
    """The earlier attempt this seal exactly preserves, or None.

    A seal is superseded evidence only when its source names one preserved
    attempt receipt *and* its failure payload is that receipt byte-for-byte.
    A hash reference with a different payload is corrupt or foreign, never a
    reason to write a newer seal.
    """
    sealed = (document.get("source_hashes") or {}).get("receipt")
    failure = document.get("failure")
    if not isinstance(failure, dict):
        return None
    for number in range(1, attempt):
        path = sched.attempt_path(root, arm, number)
        if not path.is_file() or sealed != sched.sha256_file(path):
            continue
        try:
            prior = json.loads(path.read_bytes())
        except (OSError, ValueError):
            return None
        return number if failure == prior else None
    return None


def _selected_terminal_seal(output, root, arm, receipt, evidence, source):
    """Choose the immutable seal for this exact attempt.

    The canonical seal is never rewritten. If it belongs to a superseded
    attempt, a later successful attempt is sealed in an exact-qualified
    sibling. Any seal that neither binds this receipt nor provably belongs to
    the retry history is a refusal, never something to overwrite or trust.
    """
    canonical = output / "terminal_evidence.json"
    if not canonical.exists() and not canonical.is_symlink():
        return seal_terminal_evidence(output, evidence, source)[0]
    document = sealed_document(canonical)
    sealed = document["source_hashes"]
    if sealed.get("receipt") == source.get("receipt"):
        return canonical
    attempt = receipt.get("attempt")
    if (receipt.get("outcome") != "success"
            or type(attempt) is not int or attempt < 2):
        raise ValueError(
            "existing terminal seal is not bound to the current receipt")
    if superseded_seal_attempt(root, arm, attempt, document) is None:
        raise ValueError(
            "existing terminal seal is not bound to a superseded attempt")
    target = output / attempt_seal_name(attempt)
    if target.exists() or target.is_symlink():
        other = sealed_document(target)
        if other.get("source_hashes") != source:
            raise ValueError(
                "attempt terminal seal differs from current receipt")
        return target
    return seal_terminal_evidence(output, evidence, source,
                                  name=target.name)[0]


def retire_finished_arm(root, arm, receipt, report, *, parallel=False,
                        launcher_binding=None):
    """Use common terminal retirement only with current guarded-launcher proof.

    ``launcher_binding`` is the exact launcher/lease proof summary the caller
    used. When present it is sealed alongside the failure receipt so a later
    reader can tell a historical launcher teardown from a substituted fresh
    exact-CID absence probe.
    """
    root = Path(root).resolve()
    cid = report.get("retention_container_id")
    log_hash = report.get("runner_receipt_sha256")
    if (not sched.SHA256.fullmatch(cid or "")
            or not sched.SHA256.fullmatch(log_hash or "")
            or receipt.get("runner_receipt_sha256") != log_hash):
        return None
    output = arm_output_dir(root, arm)
    if (not output.is_dir() or output.is_symlink()
            or not output.resolve().is_relative_to(root / "outputs")):
        return None
    with (root / ".global-worker.lock").open("a+") as lock:
        try:
            fcntl.flock(lock, (fcntl.LOCK_SH if parallel else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        if not _observed_dead(root, cid):
            return None
        if sched.verify_receipt(root, arm) != receipt:
            raise ValueError("terminal PX receipt changed before retirement")
        source = {"receipt": sched.sha256_file(sched.receipt_path(root, arm)),
                  "launcher_log": log_hash, "launcher_container_id": cid}
        evidence = {"launcher_container_id": cid}
        if receipt["outcome"] == "success":
            evidence["native_outputs"] = native_artifacts(output)
        if launcher_binding is not None:
            evidence["launcher_binding"] = dict(launcher_binding)
        if receipt["outcome"] == "success":
            if reclaimable_receipt(root, arm) != receipt:
                raise ValueError("terminal PX results are not reclaimable")
            ident = sched.receipt_id(arm)
            for path in (root / "results" / (ident + "-results.json"),
                         root / "diagnostics" / (ident + ".json")):
                source[path.name] = sched.sha256_file(path)
            # Hash the same canonical outputs that the common retention policy
            # verifies, without executing or changing any scientific measurement.
            from benchmarks.podman_full_micall import score_outputs
            evidence["metrics"] = score_outputs(output, None)
            from .sam_metrics import public_diagnostics
            evidence["public_diagnostics"] = public_diagnostics(output)
            if evidence["metrics"]["outputs"][sched.MAX_ARTIFACT].get("sha256") != receipt["output_sha256"]:
                raise ValueError("terminal PX consensus differs from receipt")
        else:
            evidence["failure"] = receipt
            evidence["retention_profile"] = "failure-receipt-only"
        # Keep every existing seal immutable. A success after a superseded
        # attempt gets its own exact-qualified seal; the stale one is preserved
        # as failure evidence but can never bind the current receipt.
        evidence_path = _selected_terminal_seal(
            output, root, arm, receipt, evidence, source)
        # Shared-codec compression runs inside the common policy only after
        # the dead-container probe and this sealed receipt are verified, so
        # PX and P1 completed arms get identical shrink-only post-core behaviour.
        return terminal_retire(output, evidence_path=evidence_path,
                               container_dead=lambda: _observed_dead(root, cid),
                               source_hashes=source)


def _remap_terminal_cid(root, arm, attempt, receipt):
    """Bind the exact successful remap attempt to its teardown CID."""
    from . import remap_runner
    root, attempt = Path(root).resolve(), Path(attempt)
    alias, run_id = arm["alias"], receipt.get("run_id")
    if (not remap_runner.ALIAS.fullmatch(alias)
            or not isinstance(run_id, str)
            or not remap_runner.RUN_ID.fullmatch(run_id)
            or receipt.get("status") != "measured"
            or receipt.get("failure_reason") is not None
            or attempt.resolve() != attempt
            or attempt.parent != root / "remap" / "attempts"
            or not attempt.is_dir()
            or not attempt.name.startswith(alias + "-")
            or not attempt.name.endswith("-" + run_id)):
        return None
    resource = receipt.get("resource")
    try:
        cid = remap_runner.validate_whole_container_observation(
            resource, guard=remap_runner.GUARD)["bound_cid"]
    except (TypeError, ValueError):
        return None
    guard = resource.get("guard_receipt")
    if not isinstance(guard, dict):
        return None
    teardown = guard.get("teardown")
    unmount = guard.get("unmount_proof")
    if (not isinstance(teardown, dict) or not isinstance(unmount, dict)
            or receipt.get("guard_receipt") != guard
            or guard.get("observation_ended") is not True
            or guard.get("bound_cid") != cid or teardown.get("cid") != cid
            or teardown.get("container_removed") is not True
            or teardown.get("fresh_absence_check") is not True
            or unmount.get("pilot_container_id") != cid
            or unmount.get("unmount_verified") is not True
            or unmount.get("fresh_absence_check") is not True):
        return None
    return cid


def _remap_terminal_evidence(root, arm, attempt, receipt, cid, *, dead):
    """Verify terminal source/score/log bindings under the worker barrier."""
    if not dead(root, cid):
        return None
    canonical = sched.remap_receipt_path(root, arm["alias"])
    original = attempt / "receipt.json"
    final = attempt / "conseq.csv"
    if (any(not p.is_file() or p.resolve() != p
            for p in (canonical, original, final))
            or canonical.read_bytes() != original.read_bytes()
            or sched.verify_remap_receipt(root, arm) != receipt
            or sched.sha256_file(final) != receipt["outputs"]["conseq_csv_sha256"]
            or receipt["outputs"].get("final_max_path_retained") != str(final)):
        raise ValueError("remap terminal evidence changed before retirement")
    from .remap_pilot_controller import RETENTION_SCHEMA
    manifest = attempt / "retention.json"
    if not manifest.is_file() or manifest.is_symlink():
        return None
    record = json.loads(manifest.read_bytes())
    receipt_sha = sched.sha256_file(original)
    if (not isinstance(record, dict)
            or record.get("schema") != RETENTION_SCHEMA
            or record.get("attempt_dir") != str(attempt)
            or record.get("receipt_sha256") != receipt_sha
            or record.get("retained") is not True
            or record.get("missing_logs") != {}
            or record.get("log_integrity_failure") != {}):
        return None
    logs = record.get("logs")
    if not isinstance(logs, dict) or not logs:
        return None
    for name, digest in logs.items():
        path = attempt / "logs" / name
        if (Path(name).name != name or not path.is_file()
                or path.resolve() != path
                or sched.sha256_file(path) != digest):
            return None
    score_path = attempt / "posthoc-score.json"
    if not score_path.is_file() or score_path.is_symlink():
        return None
    score_record = json.loads(score_path.read_bytes())
    score_metadata = receipt["outputs"].get("posthoc_scoring")
    if (not isinstance(score_record, dict)
            or not isinstance(score_metadata, dict) or not score_metadata
            or score_record.get("score") != receipt.get("score")
            or any(score_record.get(key) != value
                   for key, value in score_metadata.items())):
        return None
    sources = {"receipt": receipt_sha, "container": cid,
               "retention": sched.sha256_file(manifest),
               "posthoc_score": sched.sha256_file(score_path)}
    evidence = {"metrics": {"outputs": {
        "conseq.csv": {"sha256": receipt["outputs"]["conseq_csv_sha256"]}}}}
    uncovered_pin = receipt["outputs"].get("conseq_all_csv_sha256")
    if uncovered_pin is not None:
        uncovered = attempt / "conseq_all.csv"
        if (not uncovered.is_file() or uncovered.resolve() != uncovered
                or sched.sha256_file(uncovered) != uncovered_pin):
            raise ValueError("remap unfiltered evidence changed before retirement")
        evidence["metrics"]["outputs"]["conseq_all.csv"] = {"sha256": uncovered_pin}
    return sources, evidence


def retire_published_remap(root, arm, attempt, receipt, *, parallel=False):
    """Retire scratch only from a verified, published successful remap arm."""
    root, attempt = Path(root).resolve(), Path(attempt)
    cid = _remap_terminal_cid(root, arm, attempt, receipt)
    if cid is None:
        return None
    with (root / ".global-worker.lock").open("a+") as lock:
        try:
            fcntl.flock(lock, (fcntl.LOCK_SH if parallel else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        binding = _remap_terminal_evidence(root, arm, attempt, receipt, cid,
                                           dead=_observed_dead)
        if binding is None:
            return None
        sources, evidence = binding
        seal = attempt / "terminal_evidence.json"
        if not seal.exists() and not seal.is_symlink():
            seal_terminal_evidence(attempt, evidence, sources)
        # Remap score recovery still requires the original plain conseq.csv.
        return terminal_retire(attempt, evidence_path=seal, source_hashes=sources,
                               container_dead=lambda: _observed_dead(root, cid),
                               compress_tables=False)


def retire_failed_remap(root, arm, attempt, receipt, *, parallel=False):
    """Retire a failed local remap attempt only with its own exact proof.

    Infrastructure failures need not be published, and must not acquire a
    scientific score just to qualify for storage maintenance.
    """
    from . import remap_runner
    from .remap_pilot_controller import RETENTION_SCHEMA
    from fail_closed_guard.teardown import valid_proof
    root, attempt = Path(root).resolve(), Path(attempt)
    alias, run_id = arm["alias"], receipt.get("run_id")
    if (receipt.get("status") != "failed" or receipt.get("alias") != alias
            or receipt.get("score") is not None or receipt.get("seconds") is not None
            or not receipt.get("failure_reason")
            or not remap_runner.ALIAS.fullmatch(alias)
            or not isinstance(run_id, str) or not remap_runner.RUN_ID.fullmatch(run_id)
            or attempt.resolve() != attempt or not attempt.is_dir()
            or attempt.parent != root / "remap" / "attempts"
            or not attempt.name.startswith(alias + "-")
            or not attempt.name.endswith("-" + run_id)
            or receipt.get("inputs", {}).get("read_sha256") != arm["input_sha256"]):
        return None
    resource = receipt.get("resource") or {}
    guard = receipt.get("guard_receipt") or {}
    cid = guard.get("bound_cid") or ""
    unmount = guard.get("unmount_proof") or {}
    if (not sched.SHA256.fullmatch(cid)
            or resource.get("guard_receipt") != guard
            or resource.get("bound_cid") != cid
            or guard.get("observation_ended") is not True
            or not valid_proof(guard.get("teardown"), cid)
            or unmount.get("pilot_container_id") != cid
            or unmount.get("unmount_verified") is not True
            or unmount.get("fresh_absence_check") is not True):
        return None
    with (root / ".global-worker.lock").open("a+") as lock:
        try:
            fcntl.flock(lock, (fcntl.LOCK_SH if parallel else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        original = attempt / "receipt.json"
        manifest = attempt / "retention.json"
        if any(not p.is_file() or p.resolve() != p for p in (original, manifest)):
            return None
        if json.loads(original.read_bytes()) != receipt:
            return None
        payload = dict(receipt)
        if payload.pop("receipt_sha256", None) != remap_runner.digest(payload):
            return None
        record = json.loads(manifest.read_bytes())
        receipt_sha = sched.sha256_file(original)
        if (record.get("schema") != RETENTION_SCHEMA
                or record.get("attempt_dir") != str(attempt)
                or record.get("receipt_sha256") != receipt_sha
                or record.get("retained") is not True
                or record.get("missing_logs") != {}
                or record.get("log_integrity_failure") != {}):
            return None
        logs = record.get("logs")
        if not isinstance(logs, dict) or not logs:
            return None
        for name, digest in logs.items():
            path = attempt / "logs" / name
            if (Path(name).name != name or path.resolve() != path
                    or not path.is_file() or sched.sha256_file(path) != digest):
                return None
        if not _observed_dead(root, cid):
            return None
        sources = {"receipt": receipt_sha, "container": cid,
                   "retention": sched.sha256_file(manifest)}
        evidence = {"failure": receipt, "native_outputs": native_artifacts(attempt)}
        outputs = {}
        for name, key in (("conseq.csv", "conseq_csv_sha256"),
                          ("conseq_all.csv", "conseq_all_csv_sha256")):
            if receipt["outputs"].get(key) is not None:
                outputs[name] = {"sha256": receipt["outputs"][key]}
        if outputs:
            evidence["metrics"] = {"outputs": outputs}
        seal = attempt / "terminal_evidence.json"
        if not seal.exists() and not seal.is_symlink():
            seal_terminal_evidence(attempt, evidence, sources)
        return terminal_retire(attempt, evidence_path=seal, source_hashes=sources,
                               container_dead=lambda: _observed_dead(root, cid),
                               compress_tables=False)


def _disposable_entries(root, arm):
    output_dir = arm_output_dir(root, arm)
    entries = []
    for name in sorted(DISPOSABLE_DIRS):
        target = output_dir / name
        if target.is_dir() and not target.is_symlink():
            entries.append(target)
    for name in sorted(DISPOSABLE_FILES):
        target = output_dir / name
        if target.is_file() and not target.is_symlink():
            entries.append(target)
    return entries


def _assert_disposable(target, root, arm):
    """Refuse path escapes, symlinks and anything outside the arm policy."""
    resolved = Path(target).resolve()
    base = Path(root).resolve()
    output_dir = arm_output_dir(base, arm).resolve()
    if not resolved.is_relative_to(output_dir) or resolved == output_dir:
        raise ValueError("retention target escaped the arm output directory")
    name = resolved.name
    if Path(target).is_symlink():
        raise ValueError("retention target is a symlink")
    if name in DISPOSABLE_DIRS and resolved.is_dir():
        return resolved
    if name in DISPOSABLE_FILES and resolved.is_file():
        return resolved
    raise ValueError("retention target is not disposable")


def _remove(target):
    if target.is_dir():
        if target.name == "scratch":
            promote_finals(target.parent)
        shutil.rmtree(target)
    else:
        target.unlink()
    remove_visuals(target.parent)


def reclaim_one(root, arm, target=None):
    """Reclaim one disposable artifact after immediate revalidation."""
    base = Path(root).resolve()
    if reclaimable_receipt(base, arm) is None:
        return None
    candidates = _disposable_entries(base, arm)
    if target is None:
        if not candidates:
            return None
        removed = []
        for item in candidates:
            # Revalidate before every destructive action; never trust a stale plan.
            if reclaimable_receipt(base, arm) is None:
                raise ValueError("retention became ineligible during deletion")
            resolved = _assert_disposable(item, base, arm)
            _remove(resolved)
            removed.append(str(resolved))
        return {"removed": removed, "reason": "diagnostics_measured_hashes_verified"}
    resolved = _assert_disposable(target, base, arm)
    if resolved not in [path.resolve() for path in candidates]:
        raise ValueError("scratch path is not a verified disposable target")
    _remove(resolved)
    return {"removed": [str(resolved)],
            "reason": "diagnostics_measured_hashes_verified"}


def _arm_from_receipt(receipt):
    return {key: receipt[key] for key in (
        "tool_id", "cohort", "alias", "source_commit", "adapter_commit",
        "image_sha256", "input_sha256")}


def plan(root, arms, allocated=None):
    """Compute a hash-verified retention plan without removing any artifact."""
    measure = allocated or exploratory_space.allocated
    base = Path(root).resolve()
    reclaim, preserved, infra = [], [], []
    total = measure(base)
    scratch_bytes = 0
    for arm in arms:
        receipt = sched.verify_receipt(base, arm)
        if receipt is None:
            continue
        if is_infrastructure(receipt):
            infra.append({"alias": arm["alias"], "cohort": arm["cohort"],
                          "failure_reason": receipt["failure_reason"]})
        if receipt["outcome"] != "success" or is_infrastructure(receipt):
            preserved.append({"alias": arm["alias"], "cohort": arm["cohort"],
                              "tool_id": arm["tool_id"]})
            continue
        if reclaimable_receipt(base, arm) is None:
            continue
        entry_arm = _arm_from_receipt(receipt)
        for target in _disposable_entries(base, arm):
            size = measure(target) if target.is_dir() else target.stat().st_blocks * 512
            if target.name == "scratch":
                for source, dest in _promotion_plan(target.parent) or ():
                    if not dest.exists():
                        size -= (measure(source) if source.is_dir()
                                 else source.stat().st_blocks * 512)
            scratch_bytes += max(0, size)
            reclaim.append({**entry_arm, "target": str(target.resolve()),
                            "kind": "dir" if target.is_dir() else "file"})
    retained = total - scratch_bytes
    return {
        "schema": SCHEMA,
        "total_bytes": total, "reclaimable_bytes": scratch_bytes,
        "projected_retained_bytes": retained,
        "reclaim": reclaim, "preserved_attempts": preserved,
        "infrastructure_failures": infra,
    }


def apply(root, decision):
    """Revalidate and remove only currently eligible disposable artifacts."""
    if not isinstance(decision, dict) or decision.get("schema") != SCHEMA:
        raise ValueError("retention decision schema mismatch")
    base = Path(root).resolve()
    removed = []
    for entry in decision.get("reclaim", []):
        arm = {key: entry[key] for key in (
            "tool_id", "cohort", "alias", "source_commit", "adapter_commit",
            "image_sha256", "input_sha256")}
        # Never trust plan freshness: recheck receipt, hashes and completeness.
        if reclaimable_receipt(base, arm) is None:
            raise ValueError("stale retention plan: arm no longer reclaimable")
        target = _assert_disposable(entry["target"], base, arm)
        current = [path.resolve() for path in _disposable_entries(base, arm)]
        if target not in current:
            raise ValueError("stale retention plan: target not disposable")
        _remove(target)
        removed.append(str(target))
    return removed
