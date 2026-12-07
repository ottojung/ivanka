"""Read-only audit and guarded automatic retirement for sealed terminal arms.

Dry-run by default. The audit never takes worker locks and never deletes.
Apply delegates to the existing clean_run proof path, which enforces the
shared worker barrier, exact CID/lease absence and sealed-evidence checks.
"""
import argparse
import hashlib
import json
from pathlib import Path

from benchmarks import retained_artifacts as r
from benchmarks.assembler_bench.exploratory_runtime import pilot
from benchmarks.clean_run import SharedStore, clean_one, discover
from benchmarks.retention_policy import POLICY

SCHEMA = r.RECEIPT_SCHEMA


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sealed_record(path: Path):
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
    except Exception as exc:  # noqa: BLE001
        return {**record, "status": "refused", "reason": str(exc)}
    planned_bytes = 0
    for item in files:
        try:
            st = item.lstat()
        except FileNotFoundError:
            continue
        if st.st_nlink == 1:
            planned_bytes += st.st_blocks * 512
    record["planned_files"] = len(files)
    record["planned_bytes"] = planned_bytes
    record["planned_paths"] = [str(p) for p in files]
    record["status"] = "sealed_no_reclaim" if not files else "sealed_reclaimable"
    return record


def audit(root: Path, *, shared_root: Path = pilot.ROOT):
    root = root.resolve()
    store = SharedStore(shared_root.resolve())
    rows = []
    seen = set()
    for folder in discover(root, store.root):
        evidence = folder / "terminal_evidence.json"
        if evidence.exists() or evidence.is_symlink():
            key = str(folder)
            if key in seen:
                continue
            seen.add(key)
            rows.append(_sealed_record(evidence))
        else:
            # discover() may return unsealed arms; record but never delete.
            try:
                files, _ = r.deletion_plan(folder)
            except Exception:  # noqa: BLE001
                files = []
            rows.append({"path": str(folder), "status": "missing_terminal_evidence",
                         "planned_files": len(files),
                         "planned_bytes": sum(p.lstat().st_blocks * 512 for p in files
                                              if p.exists() and p.lstat().st_nlink == 1)})
    return rows


def write_manifest(rows, *, root: Path, manifest_path: Path, audit_log_path: Path):
    summary = {}
    for row in rows:
        summary[row["status"]] = summary.get(row["status"], 0) + 1
    manifest = {
        "schema": "ivanka.auto-terminal-retire.manifest.v1",
        "policy": POLICY,
        "root": str(root),
        "audit_log": str(audit_log_path),
        "rollback_safe": True,
        "mode": "dry-run",
        "summary": summary,
        "entries": [{k: v for k, v in row.items() if k != "planned_paths"}
                    for row in rows],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--shared-root", type=Path, default=pilot.ROOT)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--audit-log", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        parser.error("root must be a directory")
    rows = audit(root, shared_root=args.shared_root)
    args.audit_log.parent.mkdir(parents=True, exist_ok=True)
    with args.audit_log.open("w") as log:
        for row in rows:
            log.write(json.dumps(row, sort_keys=True) + "\n")
    manifest = write_manifest(rows, root=root, manifest_path=args.manifest,
                              audit_log_path=args.audit_log)
    if args.apply:
        # Apply only through clean_run's lock/CID/lease/seal proof path.
        store = SharedStore(args.shared_root.resolve())
        applied = []
        for row in rows:
            if row["status"] != "sealed_reclaimable":
                applied.append(row)
                continue
            try:
                result = clean_one(Path(row["path"]), store, True)
            except Exception as exc:  # noqa: BLE001
                result = {"path": row["path"], "status": "refused", "reason": str(exc)}
            applied.append(result)
        manifest["mode"] = "apply"
        manifest["applied"] = applied
        args.manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"summary": manifest["summary"], "manifest": str(args.manifest),
                      "audit_log": str(args.audit_log), "mode": manifest["mode"]},
                     sort_keys=True))
    return 1 if any(r["status"] not in ("sealed_no_reclaim", "cleaned", "planned") for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
