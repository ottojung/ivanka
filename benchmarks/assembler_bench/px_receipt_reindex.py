"""Recover a canonical PX receipt orphaned by an interrupted index write.

The canonical receipt is durable before its digest enters the receipt index.
A writer that dies between those two writes (for example on a full filesystem)
leaves valid terminal evidence that every plan read rejects as unindexed.
Recovery never trusts the orphan itself: the expected arm identity comes from
the caller, the normal receipt identity/terminal/pin checks are re-applied,
prior attempts and one-shot retry authorization are re-derived, and an
existing index entry is never replaced. Dry-run is the default; ``--apply``
performs one index update under the exclusive receipt transaction lock and
records an audit sidecar.
"""
import argparse
import hashlib
import json
from pathlib import Path

from . import px_cohort_scheduler as sched

AUDIT_SCHEMA = "ivanka.px.receipt-reindex-audit.v1"


def audit_path(root, identifier, digest):
    return Path(root) / "receipts" / "reindex-audit" / (
        f"{identifier}.{digest[:16]}.json")


def _verify_attempt_chain(root, arm, data):
    """Mirror the canonical read path for preserved attempts and one-shots."""
    attempt = data.get("attempt", 1)
    for prior_attempt in range(1, min(attempt, sched.AUTHORIZED_EXTRA_ATTEMPT)):
        preserved = sched.attempt_path(root, arm, prior_attempt)
        if not preserved.is_file():
            raise ValueError("preserved attempt receipt is missing")
        prior = sched._verify_receipt_data(json.loads(preserved.read_bytes()), arm)
        recorded_attempt = prior.get("attempt")
        if recorded_attempt is None:
            if prior_attempt != 1:
                raise ValueError("only infrastructure failures may be retried")
            recorded_attempt = prior_attempt
        if (recorded_attempt != prior_attempt
                or prior.get("outcome") != "failure"
                or prior.get("failure_reason")
                not in sched.INFRASTRUCTURE_FAILURE_REASONS):
            raise ValueError("only infrastructure failures may be retried")
    if attempt == sched.AUTHORIZED_EXTRA_ATTEMPT:
        from . import px_retry_authorization as authz
        if authz.verify_spent(root, arm) is None:
            raise ValueError("extra PX attempt is not authorized or consumed")


def _verified(root, arm):
    """Return (path, digest, receipt) or None, refusing changed bytes."""
    identifier = sched.receipt_id(arm)
    path = sched.receipt_path(root, arm)
    if path.is_symlink():
        raise ValueError("canonical receipt is a symbolic link")
    if not path.is_file():
        return None
    blob = path.read_bytes()
    digest = hashlib.sha256(blob).hexdigest()
    recorded = sched._load_index(root).get(identifier)
    if recorded is not None and recorded != digest:
        raise ValueError("indexed receipt bytes changed; refusing to replace")
    data = json.loads(blob)
    sched._verify_receipt_data(data, arm)
    _verify_attempt_chain(root, arm, data)
    return path, digest, data


def inspect_receipt(root, arm):
    """Classify one canonical receipt without writing anything."""
    identifier = sched.receipt_id(arm)
    verified = _verified(root, arm)
    if verified is None:
        return {"receipt_id": identifier, "action": "absent"}
    _, digest, data = verified
    recorded = sched._load_index(root).get(identifier)
    return {"receipt_id": identifier,
            "action": "indexed" if recorded is not None else "would-index",
            "receipt_sha256": digest,
            "attempt": data.get("attempt", 1),
            "outcome": data.get("outcome")}


def apply_receipt(root, arm):
    """Index one verified orphan under the exclusive receipt transaction."""
    with sched.receipt_transaction(root, write=True):
        result = inspect_receipt(root, arm)
        if result["action"] != "would-index":
            return result
        identifier = result["receipt_id"]
        entries = sched._load_index(root)
        if identifier in entries:
            raise ValueError("receipt index changed during recovery")
        entries[identifier] = result["receipt_sha256"]
        sched._write_index(root, entries)
        sched._atomic_json(audit_path(root, identifier, result["receipt_sha256"]), {
            "schema": AUDIT_SCHEMA,
            "receipt_id": identifier,
            "receipt_sha256": result["receipt_sha256"],
            "arm": sched._arm_identity(arm),
            "previous_index_entry": None,
            "action": "indexed",
        })
        return dict(result, action="indexed")


def _arms(registry):
    """Derive exact arm identities exactly as the supervisor plan does."""
    from . import px_execution
    _, tools = sched._tool_rows(registry)
    source = px_execution.load_cohort()
    hashes = source.validate(collect_hashes=True)
    arms = {}
    for cohort in sched.COHORTS:
        for tool in tools:
            for case in source.cases(cohort):
                arm = {"tool_id": tool["id"], "cohort": cohort,
                       "alias": case.alias,
                       "input_sha256": hashes[(cohort, case.alias)],
                       **{key: tool[key] for key in (
                           "source_commit", "adapter_commit", "image_sha256")}}
                arms[sched.receipt_id(arm)] = arm
    return arms


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--registry", type=Path, required=True,
                        help="registry that independently derives arm identity")
    parser.add_argument("--receipt-id", action="append", required=True,
                        dest="receipt_ids")
    parser.add_argument("--apply", action="store_true",
                        help="write the verified index entry (default: dry run)")
    args = parser.parse_args(argv)
    arms = _arms(args.registry)
    results = []
    for identifier in args.receipt_ids:
        if identifier not in arms:
            raise SystemExit("unknown receipt identity: " + identifier)
        arm = arms[identifier]
        results.append(apply_receipt(args.root, arm) if args.apply
                       else inspect_receipt(args.root, arm))
    print(json.dumps({"schema": "ivanka.px.receipt-reindex.v1",
                      "applied": bool(args.apply), "results": results},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
