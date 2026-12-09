"""Guarded automatic retirement for sealed terminal arms.

Dry-run by default: the audit never takes worker locks and never deletes.
``--apply`` is explicit and only retires entries that are *both* sealed with
terminal evidence *and* canonically receipt-bound. It delegates each deletion
to the existing ``clean_run`` proof path, which enforces the shared worker
barrier, exact CID/lease absence and sealed-evidence checks.

A durable manifest is written (and fsynced) before any deletion, so an
interrupted apply still records exactly what it was allowed to touch. Plan
stubs without an executed attempt, unsealed attempts, historical remap
exclusions and ambiguous/unmatched receipts are never eligible.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time

from benchmarks import retained_artifacts as r
from benchmarks.assembler_bench.exploratory_runtime import pilot
from benchmarks.clean_run import (SharedStore, clean_one, discover,
                                  px_arm_identity, unsealed_px_identity)
from benchmarks.retention_policy import POLICY

SCHEMA = r.RECEIPT_SCHEMA
CANONICAL_INDEX_SCHEMA = "ivanka.px.case.receipt-index.v1"
_PX_ARM = re.compile(r"(?P<tool>.+)-PX-(?P<alias>[RH][0-9]{3})")
_SHA256 = re.compile(r"[0-9a-f]{64}")
MANIFEST_SCHEMA = "ivanka.auto-terminal-retire.manifest.v1"
ELIGIBLE = "sealed_reclaimable"
# Audit-only: exact watchdog terminal identity on an unsealed PX arm.  Actual
# deletion of these arms stays with the reviewed clean_run plan, not the
# automatic sealed-only apply below.
WATCHDOG_ELIGIBLE = "watchdog_terminal_reclaimable"


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _planned(files):
    """Count only files that still exist and have no other hard link."""
    total = 0
    kept = []
    for item in files:
        try:
            st = item.lstat()
        except FileNotFoundError:
            continue
        kept.append(str(item))
        if st.st_nlink == 1:
            total += st.st_blocks * 512
    return kept, total


def _json_file(path):
    try:
        if path.is_symlink() or not path.is_file():
            return None
        return json.loads(path.read_bytes())
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def _sealed_record(path):
    sidecar = path.with_name(path.name + ".sha256")
    record = {"path": str(path.parent), "evidence": str(path),
              "schema_expected": SCHEMA}
    if not path.is_file() or path.is_symlink():
        return {**record, "status": "missing_terminal_evidence"}
    if not sidecar.is_file() or sidecar.is_symlink():
        return {**record, "status": "invalid_terminal_evidence",
                "reason": "missing sidecar"}
    payload = path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if sidecar.read_text().strip() != digest:
        return {**record, "status": "invalid_terminal_evidence",
                "reason": "sidecar digest mismatch"}
    try:
        doc = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
        return {**record, "status": "invalid_terminal_evidence",
                "reason": type(exc).__name__}
    record["evidence_sha256"] = digest
    record["schema"] = doc.get("schema")
    record["sealed"] = doc.get("sealed")
    if doc.get("schema") != SCHEMA or doc.get("sealed") is not True:
        return {**record, "status": "invalid_terminal_evidence",
                "reason": "schema or seal invalid"}
    source = doc.get("source_hashes")
    if not isinstance(source, dict) or not source:
        return {**record, "status": "invalid_terminal_evidence",
                "reason": "missing source_hashes"}
    record["source_hashes"] = source
    record["has_metrics"] = isinstance(doc.get("metrics"), dict)
    record["has_failure"] = "failure" in doc
    if not record["has_metrics"] and not record["has_failure"]:
        return {**record, "status": "invalid_terminal_evidence",
                "reason": "no metrics or failure"}
    try:
        files, _ = r.deletion_plan(path.parent)
    except Exception as exc:  # noqa: BLE001 - policy refusal is reported verbatim
        return {**record, "status": "refused", "reason": str(exc)}
    planned, planned_bytes = _planned(files)
    record["planned_files"] = len(files)
    record["planned_bytes"] = planned_bytes
    record["planned_paths"] = planned
    record["status"] = "sealed_no_reclaim" if not files else "sealed_reclaimable"
    return record


def _identity(folder):
    """Best-effort attempt identity from the arm's own receipt or plan."""
    for name in ("receipt.json", "plan.json"):
        doc = _json_file(folder / name)
        if isinstance(doc, dict):
            attempt_id = doc.get("attempt_id")
            if isinstance(attempt_id, str) and attempt_id:
                return attempt_id, doc
    return None, None


def _px_receipt_id(folder):
    """Canonical PX receipt id for an arm named ``<tool>-PX-<alias>``.

    The exact alias at the end of the directory name excludes preserved
    attempt directories such as ``<tool>-PX-R043.attempt-001``, which are not
    the canonical arm output directory for an indexed receipt.
    """
    if _PX_ARM.fullmatch(folder.name) is None:
        return None
    return px_arm_identity(folder)


def _receipt_keys(folder, attempt_id):
    """All receipt identities this arm can be joined to the index by."""
    keys = []
    if isinstance(attempt_id, str) and attempt_id:
        keys.append(attempt_id)
    receipt_id = _px_receipt_id(folder)
    if receipt_id is not None and receipt_id not in keys:
        keys.append(receipt_id)
    return keys


def _receipt_index(root):
    """Receipt identities indexed under root, or None when absent.

    A canonical PX index is authoritative when present: its ``entries`` map
    each receipt id (``<tool>-<cohort>-PX-<alias>``) to the sha256 of
    ``receipts/<id>.json``. A present but malformed canonical index indexes
    nothing, so classification fails closed instead of falling back to
    globbing operational receipt files. Roots without a canonical index keep
    the legacy ``attempt_id`` scan used by remap-style roots.
    """
    receipts = root / "receipts"
    if receipts.is_symlink() or not receipts.is_dir():
        return None
    index_path = receipts / "index.json"
    if index_path.is_symlink() or index_path.exists():
        doc = _json_file(index_path)
        entries = doc.get("entries") if isinstance(doc, dict) else None
        if (not isinstance(doc, dict)
                or doc.get("schema") != CANONICAL_INDEX_SCHEMA
                or not isinstance(entries, dict)
                or any(not isinstance(key, str) or not key
                       or "/" in key or "\\" in key
                       or not isinstance(value, str)
                       or not _SHA256.fullmatch(value)
                       for key, value in entries.items())):
            return {}
        return {key: [str(receipts / (key + ".json"))] for key in entries}
    index = {}
    for path in sorted(receipts.glob("*.json")):
        doc = _json_file(path)
        if not isinstance(doc, dict):
            continue
        attempt_id = doc.get("attempt_id")
        if isinstance(attempt_id, str) and attempt_id:
            index.setdefault(attempt_id, []).append(str(path))
    return index


def _index_status(keys, index, *, sealed):
    if index is None or not keys:
        return None
    if isinstance(keys, str):
        keys = [keys]
    if any(len(index.get(key, ())) > 1 for key in keys):
        return {"status": ("sealed_receipt_ambiguous" if sealed
                           else "receipt_ambiguous"),
                "reason": "multiple canonical receipts share this receipt identity"}
    if sealed and not any(key in index for key in keys):
        return {"status": "sealed_receipt_unmatched",
                "reason": "receipt identity is absent from the canonical receipt index"}
    return None


def _watchdog_binding(folder, store):
    """Exact retryable-watchdog attribution, or None for any other arm."""
    bound = unsealed_px_identity(folder, store, watchdog_only=True)
    if bound is None:
        return None
    ident, _, _, cid, proof, _ = bound
    return {"status": WATCHDOG_ELIGIBLE, "ident": ident,
            "launcher_container_id": cid, "launcher_binding": proof}


def _unsealed_record(folder, index, *, store=None, watchdog_binding=None):
    record = {"path": str(folder)}
    plan = _json_file(folder / "plan.json")
    receipt = _json_file(folder / "receipt.json")
    retention = _json_file(folder / "retention.json")
    attempt_id = None
    if isinstance(receipt, dict):
        attempt_id = receipt.get("attempt_id")
    if not isinstance(attempt_id, str) and isinstance(plan, dict):
        attempt_id = plan.get("attempt_id")
    if isinstance(attempt_id, str):
        record["attempt_id"] = attempt_id
    receipt_id = _px_receipt_id(folder)
    if receipt_id is not None:
        record["receipt_id"] = receipt_id
    keys = _receipt_keys(folder, attempt_id)
    try:
        files, _ = r.deletion_plan(folder)
    except Exception:  # noqa: BLE001 - unsealed arms are never deleted
        files = []
    planned, planned_bytes = _planned(files)
    record["planned_files"] = len(files)
    record["planned_bytes"] = planned_bytes
    record["planned_paths"] = planned
    if (isinstance(plan, dict) and plan.get("executed") is False
            and receipt is None and retention is None):
        # A plan stub whose canonical receipt points at an external,
        # unsealed historical attempt (the R001 remap exclusion).
        record["status"] = "historical_exclusion_plan_only"
        return record
    indexed = _index_status(keys, index, sealed=False)
    if indexed is not None:
        return {**record, **indexed}
    if index is not None and keys:
        record["canonical_receipt_indexed"] = any(key in index for key in keys)
    record["status"] = "missing_terminal_evidence"
    if (watchdog_binding is not None and store is not None
            and folder.parent == store.root / "outputs"):
        try:
            bound = watchdog_binding(folder, store)
        except Exception as exc:  # noqa: BLE001 - refusal is recorded verbatim
            record["binding_refusal"] = str(exc)
        else:
            if isinstance(bound, dict):
                record.update(bound)
    return record


def _check_root(root, shared_root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("root must be a real directory")
    if root.resolve() != root:
        raise ValueError("root must be a canonical path without symlink components")
    if root in (Path("/"), Path.home()):
        raise ValueError("refusing unsafe root")
    shared = shared_root.resolve()
    if root != shared and shared.is_relative_to(root):
        raise ValueError("refusing a root that contains the shared store")


def audit(root, *, shared_root=pilot.ROOT, binding=None, watchdog_binding=None):
    """Read-only classification. Never takes locks and never deletes."""
    root = Path(root)
    shared_root = Path(shared_root)
    _check_root(root, shared_root)
    store = SharedStore(shared_root)
    index = _receipt_index(root)
    bind = binding
    rows = []
    seen = set()
    for folder in discover(root, store.root):
        if str(folder) in seen:
            continue
        seen.add(str(folder))
        evidence = folder / "terminal_evidence.json"
        if evidence.exists() or evidence.is_symlink():
            row = _sealed_record(evidence)
            attempt_id, _ = _identity(folder)
            if isinstance(attempt_id, str):
                row["attempt_id"] = attempt_id
            receipt_id = _px_receipt_id(folder)
            if receipt_id is not None:
                row["receipt_id"] = receipt_id
            if row["status"] == ELIGIBLE:
                indexed = _index_status(_receipt_keys(folder, attempt_id),
                                        index, sealed=True)
                if indexed is not None:
                    rows.append({**row, **indexed})
                    continue
                try:
                    canonical = (bind or _canonical_binding)(folder, store)
                except Exception as exc:  # noqa: BLE001 - reported, never applied
                    row = {**row, "status": "sealed_unbound", "reason": str(exc)}
                else:
                    row = {**row, "canonical_binding": True,
                           "binding_key": canonical[3] if len(canonical) > 3 else None}
            rows.append(row)
        else:
            rows.append(_unsealed_record(folder, index, store=store,
                                         watchdog_binding=watchdog_binding))
    return rows


def _canonical_binding(folder, store):
    """The existing canonical receipt/terminal binding check, read-only."""
    from benchmarks.clean_run import sealed_binding
    return sealed_binding(folder, store)


def receipt_summary(rows, index):
    if index is None:
        return None
    executed = set()
    for row in rows:
        if row["status"] == "historical_exclusion_plan_only":
            continue
        for field in ("attempt_id", "receipt_id"):
            if row.get(field):
                executed.add(row[field])
    ambiguous = sorted(key for key, paths in index.items() if len(paths) > 1)
    unmatched = sorted(set(index) - executed)
    return {"indexed": len(index), "ambiguous": ambiguous,
            "unmatched": unmatched}


def _atomic_write(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".")
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(payload, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _write_audit_log(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def _summary(rows):
    summary = {}
    for row in rows:
        summary[row["status"]] = summary.get(row["status"], 0) + 1
    return summary


def write_manifest(rows, *, root, manifest_path, audit_log_path, mode="dry-run",
                   receipts=None, results=None):
    manifest = {
        "schema": MANIFEST_SCHEMA,
        "policy": POLICY,
        "root": str(root),
        "audit_log": str(audit_log_path),
        "rollback_safe": True,
        "mode": mode,
        "created_unix": time.time(),
        "receipt_index": receipts,
        "summary": _summary(rows),
    }
    if results is not None:
        manifest["results"] = results
    # Entries retain planned paths/bytes: the durable record must be complete
    # before any deletion, not just a count.
    manifest["entries"] = rows
    _atomic_write(manifest_path, manifest)
    return manifest


def _outside(path, root):
    return not Path(path).resolve().is_relative_to(root)


def apply_rows(rows, *, root, shared_root, manifest_path, audit_log_path,
               retire=None, receipts=None):
    """Apply only sealed, canonically bound rows after a durable manifest."""
    root = Path(root)
    _check_root(root, shared_root)
    manifest_path = Path(manifest_path)
    audit_log_path = Path(audit_log_path)
    for path in (manifest_path, audit_log_path):
        if not _outside(path, root):
            raise ValueError("apply manifest and audit log must be outside the root")
    eligible = [row for row in rows if row["status"] == ELIGIBLE]
    # Validate every admitted target before the durable record or any
    # deletion: a row must never name an arm outside this exact root.
    for row in eligible:
        folder = Path(row["path"])
        if folder.resolve() != folder or not folder.is_dir():
            raise ValueError(f"unsafe eligible path: {folder}")
        if not folder.is_relative_to(root):
            raise ValueError(f"eligible path is outside the retirement root: {folder}")
    # Durable, rollback-safe record exists before the first deletion.
    write_manifest(rows, root=root, manifest_path=manifest_path,
                   audit_log_path=audit_log_path,
                   mode="apply-pending", receipts=receipts)
    store = SharedStore(Path(shared_root))
    results = {}
    for row in eligible:
        folder = Path(row["path"])
        try:
            result = (retire or clean_one)(folder, store, True)
            if result.get("status") == "conformant_unverified":
                result = {**result, "status": "already_conformant"}
        except Exception as exc:  # noqa: BLE001 - one refusal never stops others
            result = {"path": str(folder), "status": "refused",
                      "reason": str(exc)}
        results[str(folder)] = result
    return write_manifest(rows, root=root, manifest_path=manifest_path,
                          audit_log_path=audit_log_path, mode="apply",
                          receipts=receipts, results=results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--shared-root", type=Path, default=pilot.ROOT)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--audit-log", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    root = args.root
    try:
        _check_root(root, args.shared_root)
    except ValueError as exc:
        parser.error(str(exc))
    # Refuse before writing anything, including the audit log: neither the
    # manifest nor the log may become an artifact inside the retired root.
    for path in (args.manifest, args.audit_log):
        if not _outside(path, root):
            parser.error(f"manifest and audit log must be outside the root: {path}")
    index = _receipt_index(root)
    rows = audit(root, shared_root=args.shared_root,
                 watchdog_binding=_watchdog_binding)
    _write_audit_log(rows, args.audit_log)
    receipts = receipt_summary(rows, index)
    if args.apply:
        manifest = apply_rows(rows, root=root, shared_root=args.shared_root,
                              manifest_path=args.manifest,
                              audit_log_path=args.audit_log,
                              receipts=receipts)
        results = manifest["results"]
        failed = [row for row in results.values()
                  if row.get("status") not in ("cleaned", "already_conformant")]
        print(json.dumps({"summary": manifest["summary"], "results":
                          {key: value.get("status") for key, value in results.items()},
                          "manifest": str(args.manifest),
                          "audit_log": str(args.audit_log), "mode": "apply"},
                         sort_keys=True))
        return 1 if failed else 0
    manifest = write_manifest(rows, root=root, manifest_path=args.manifest,
                              audit_log_path=args.audit_log, receipts=receipts)
    print(json.dumps({"summary": manifest["summary"],
                      "manifest": str(args.manifest),
                      "audit_log": str(args.audit_log), "mode": "dry-run"},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
