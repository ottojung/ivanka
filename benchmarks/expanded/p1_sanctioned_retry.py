"""One explicit, evidence-bound exception to frozen-rival single issuance.

A frozen original-rival grant is single-issuance: any historical grant for the
same named case and rival blocks another one, even after expiry or under a
different plan or owner. This module recognizes exactly one sanctioned retry,
and only from a complete operator-issued authorization pinned by SHA-256.

Every authorization field is re-derived from durable evidence:

- exactly one prior matching grant, bound by identity and record digest;
- the exact case, rival, plan, image, source commit and prior evidence root;
- an unsealed prior attempt (no terminal summary or sealed receipt) that ended
  in a recognized infrastructure interruption with no measurement;
- a verified terminal-scratch teardown: either the exact-CID absence proof
  recorded by the attempt and re-inspected live, or the verified prelaunch
  no-spawn receipt when no container was ever created;
- a future expiry and an explicit named author.

A second matching grant, a terminal attempt, a missing or altered proof, or
any binding mismatch fails closed. This module reads evidence and never
creates a grant, launches a process or edits prior evidence.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import time

from benchmarks.fail_closed_guard.binding import CID
from benchmarks.fail_closed_guard.teardown import valid_proof

SCHEMA = "ivanka.p1.sanctioned-retry-authorization.v1"
PROOF_SCHEMA = "ivanka.p1.sanctioned-retry-proof.v1"
SHA = re.compile(r"[0-9a-f]{64}\Z")
# Guard interruptions where no trustworthy execution was established and no
# scientific outcome exists. Deliberate operator boundaries and ordinary
# capacity waits are not retroactively retried by this authorization.
INFRASTRUCTURE_INTERRUPTIONS = frozenset({
    "watchdog_failed", "watchdog_unavailable", "watchdog_unbound",
    "parallel_peer_identity_lost", "parallel_unknown_active_lease",
    "parallel_duplicate_lease", "binding_unavailable",
    "parallel_spawn_authority_unavailable",
})
TEARDOWN_METHODS = ("exact_cid_absence", "verified_prelaunch_no_spawn")


def canonical(doc):
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


def digest(doc):
    return hashlib.sha256(canonical(doc)).hexdigest()


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _mapping(value, message):
    _require(isinstance(value, dict), message)
    return value


def pinned_file(path, pin, *, label):
    path = Path(path)
    if (not isinstance(pin, str) or not SHA.fullmatch(pin)
            or path.is_symlink() or not path.is_file()
            or file_sha256(path) != pin):
        raise ValueError(f"sanctioned retry {label} pin differs")
    return path


def load(path, pin):
    """Read the pinned authorization; its fields must match its self-digest."""
    try:
        doc = json.loads(pinned_file(path, pin, label="authorization").read_bytes())
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("sanctioned retry authorization is unreadable") from exc
    _require(isinstance(doc, dict) and doc.get("schema") == SCHEMA,
             "unknown sanctioned retry authorization")
    claimed = doc.get("authorization_sha256")
    payload = {key: value for key, value in doc.items()
               if key != "authorization_sha256"}
    _require(isinstance(claimed, str) and digest(payload) == claimed,
             "sanctioned retry authorization digest differs")
    return doc


def _expiry(doc, now):
    expires = doc.get("expires_utc")
    _require(isinstance(expires, (int, float)) and not isinstance(expires, bool)
             and math.isfinite(expires) and now <= expires,
             "sanctioned retry authorization expired")
    _require(isinstance(doc.get("authorized_by"), str)
             and doc["authorized_by"].strip()
             and isinstance(doc.get("reason"), str) and doc["reason"].strip(),
             "sanctioned retry authorization lacks an explicit author")


def _grant(doc, identity, pin, grant, bindings):
    _require(doc.get("prior_grant_id") == identity
             and doc.get("prior_grant_sha256") == pin,
             "sanctioned retry prior grant binding differs")
    _require(grant.get("cases_sha256") == bindings.get("cases_sha256"),
             "sanctioned retry prior case roster differs")
    _require(grant.get("calibration_rival") == bindings.get("calibration_rival"),
             "sanctioned retry prior rival differs")
    _require(doc.get("rival") == bindings.get("calibration_rival"),
             "sanctioned retry rival differs")
    _require(grant.get("calibration_plan_sha256")
             == bindings.get("calibration_plan_sha256"),
             "sanctioned retry prior plan differs")
    _require(grant.get("image") == bindings.get("image")
             and grant.get("source_commit") == bindings.get("source_commit"),
             "sanctioned retry prior candidate differs")
    root = doc.get("prior_evidence_root")
    _require(isinstance(root, str) and grant.get("evidence_root") == root,
             "sanctioned retry prior evidence root differs")
    _require(bindings.get("evidence_root") != root,
             "sanctioned retry must use a fresh evidence root")


def _attempt(root, doc, bindings, case):
    """Re-read one unsealed attempt and bind every durable byte."""
    root = Path(root)
    _require(root.is_absolute() and root.resolve() == root
             and root.is_dir() and not root.is_symlink(),
             "sanctioned retry evidence root is unsafe")
    manifest, ledger = root / "prepared_manifest.json", root / "results.jsonl"
    _require(manifest.is_file() and not manifest.is_symlink()
             and ledger.is_file() and not ledger.is_symlink(),
             "sanctioned retry prior attempt is incomplete")
    summary = root / "summary.json"
    _require(not summary.exists() and not summary.is_symlink(),
             "sanctioned retry prior attempt is sealed")
    lines = [line for line in ledger.read_text().splitlines() if line.strip()]
    _require(len(lines) == 1, "sanctioned retry prior attempt is not a singleton")
    row = _mapping(json.loads(lines[0]), "sanctioned retry prior attempt is unreadable")
    folder = root / case
    _require(folder.is_dir() and not folder.is_symlink(),
             "sanctioned retry prior case directory differs")
    _require(not any((folder / name).exists() or (folder / name).is_symlink()
                     for name in ("terminal_evidence.json",
                                  "terminal_evidence.json.sha256",
                                  "retention.json", "summary.json")),
             "sanctioned retry prior attempt is terminal")
    _require(json.loads((folder / "case.json").read_bytes()) == row,
             "sanctioned retry prior case receipt differs")
    _require(doc.get("prior_attempt_sha256") == {
                 "results_jsonl": file_sha256(ledger),
                 "prepared_manifest": file_sha256(manifest),
                 "case": file_sha256(folder / "case.json")},
             "sanctioned retry prior attempt pin differs")
    result = _mapping(row.get("result"), "sanctioned retry prior attempt is unreadable")
    guard = _mapping(row.get("guard"), "sanctioned retry prior attempt is unreadable")
    _require(row.get("case_id") == case, "sanctioned retry prior case differs")
    _require(row.get("candidate_image") == bindings.get("image")
             and row.get("candidate_source_commit") == bindings.get("source_commit"),
             "sanctioned retry prior candidate differs")
    calibration = _mapping(row.get("calibration"),
                           "sanctioned retry prior calibration differs")
    _require(calibration.get("plan_sha256")
             == bindings.get("calibration_plan_sha256")
             and calibration.get("frozen_rival")
             == bindings.get("calibration_rival"),
             "sanctioned retry prior calibration differs")
    reason = result.get("error")
    _require(guard.get("status") == "fail_closed"
             and result.get("status") == "failed"
             and result.get("guard_error") == reason
             and reason in INFRASTRUCTURE_INTERRUPTIONS,
             "sanctioned retry prior attempt is not an infrastructure interruption")
    _require(result.get("score") is None and result.get("exit_code") is None
             and result.get("returncode") is None
             and result.get("per_truth") == {},
             "sanctioned retry prior attempt produced a measurement")
    return row, reason


def _teardown(doc, row, reason, root, case, *, no_spawn, inspect_absent):
    """Require one exact terminal-scratch teardown shape."""
    spec = doc.get("scratch_teardown") or {}
    method = spec.get("method")
    _require(method in TEARDOWN_METHODS,
             "sanctioned retry teardown method differs")
    guard = row.get("guard") or {}
    if method == "exact_cid_absence":
        cid, proof = spec.get("cid"), spec.get("proof")
        _require(isinstance(cid, str) and CID.fullmatch(cid)
                 and valid_proof(proof, cid)
                 and guard.get("teardown") == proof,
                 "sanctioned retry exact-CID teardown proof differs")
        _require(callable(inspect_absent) and inspect_absent(cid) is True,
                 "sanctioned retry container absence not re-proven")
        return {"method": method, "cid": cid}
    _require(guard.get("teardown") is None and guard.get("lease") is None
             and (row.get("result") or {}).get("argv") == [],
             "sanctioned retry no-spawn evidence is ambiguous")
    _require(callable(no_spawn), "sanctioned retry no-spawn verifier unavailable")
    proof = no_spawn(case, row, root)
    _require(isinstance(proof, dict)
             and proof == {"case": case, "reason": reason + "_prelaunch",
                           "case_sha256": spec.get("case_sha256"),
                           "batch": spec.get("evidence_root")}
             and spec.get("reason") == reason + "_prelaunch",
             "sanctioned retry no-spawn proof differs")
    return {"method": method, "reason": proof["reason"]}


def verify(doc, match, bindings, *, case, now, no_spawn=None,
           inspect_absent=None):
    """Verify one authorization against exactly one prior grant."""
    identity, pin, grant = match
    _expiry(doc, now)
    _require(doc.get("case") == case, "sanctioned retry case differs")
    _grant(doc, identity, pin, grant, bindings)
    root = Path(doc["prior_evidence_root"])
    row, reason = _attempt(root, doc, bindings, case)
    teardown = _teardown(doc, row, reason, root, case,
                         no_spawn=no_spawn, inspect_absent=inspect_absent)
    return {"schema": PROOF_SCHEMA, "prior_grant_id": identity,
            "prior_grant_sha256": pin, "case": case,
            "rival": bindings["calibration_rival"]["tool"],
            "prior_evidence_root": str(root),
            "prior_attempt_sha256": doc["prior_attempt_sha256"],
            "teardown": teardown,
            "authorization_sha256": doc["authorization_sha256"],
            "expires_utc": doc["expires_utc"]}


class SanctionedRetry:
    """One pinned authorization, verified under the caller's slot lock."""

    def __init__(self, path, pin, *, case, no_spawn=None,
                 inspect_absent=None, now=time.time):
        self.path, self.pin, self.case = Path(path), pin, case
        self.no_spawn, self.inspect_absent = no_spawn, inspect_absent
        self.now = now

    def verify(self, match, bindings):
        return verify(load(self.path, self.pin), match, bindings,
                      case=self.case, now=self.now(),
                      no_spawn=self.no_spawn,
                      inspect_absent=self.inspect_absent)
