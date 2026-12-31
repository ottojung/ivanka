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
# Founder decision 2026-12-17T18:44:15Z ("Rerun them", thread message
# cmsg_01HXcEhREUNnAc1NnrFquBucNdAQUM9iCeiHvJAvW35CZu): a frozen-rival arm
# whose published success lost its whole local evidence root to the
# 2026-12-14 disk purge may be issued once more. The later success counts
# in place of the published one only through a pinned counting table.
PURGED_SCHEMA = "ivanka.p1.sanctioned-rerun-purged-success.v1"
PURGED_PROOF_SCHEMA = "ivanka.p1.sanctioned-rerun-purged-success-proof.v1"
PURGED_DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucNdAQUM9iCeiHvJAvW35CZu",
    "utc": "2026-12-17T18:44:15Z",
    "words": "Rerun them",
}
# Founder decision 2026-12-17T19:27:14Z ("Rerun the 12", main chat message
# cmsg_01HXcEhREUNnAc1NnrFquBucPiEyuUgMsVmVsfn5DFuKCF): a frozen-rival arm
# whose published success kept its evidence root, but whose terminal seal
# predates sealing of the covered-stage nucleotide table its reliability
# weight is computed from, may be issued once more on the same terms.
UNSEALED_SCHEMA = "ivanka.p1.sanctioned-rerun-unsealed-table-success.v1"
UNSEALED_PROOF_SCHEMA = "ivanka.p1.sanctioned-rerun-unsealed-table-success-proof.v1"
UNSEALED_DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucPiEyuUgMsVmVsfn5DFuKCF",
    "utc": "2026-12-17T19:27:14Z",
    "words": "Rerun the 12",
}
# Founder decision 2026-12-17T20:47:14Z ("Rerun them", main chat message
# cmsg_01HXcEhREUNnAc1NnrFquBucE6h56cnTee3R9GYRsSNc1E): a frozen-rival arm
# on an adopted replacement input whose published outcome is a failure may
# be issued once more on the same terms. The decision covers 65 such arms,
# whose surviving records mostly show measuring-harness faults (lost
# watchdog or container identity, broken timing). Prior roots may be gone
# or kept; a kept root must hold its pinned sealed failure. The rerun counts
# in place of the failure only through the pinned counting table.
FAILED_SCHEMA = "ivanka.p1.sanctioned-rerun-failed-arm.v1"
FAILED_PROOF_SCHEMA = "ivanka.p1.sanctioned-rerun-failed-arm-proof.v1"
FAILED_DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucE6h56cnTee3R9GYRsSNc1E",
    "utc": "2026-12-17T20:47:14Z",
    "words": "Rerun them",
}
# Founder decision 2026-12-18T19:10:41Z ("Count caps, rerun rest", main chat
# message cmsg_01HXcEhREUNnAc1NnrFquBucPYNdd4fc1CL77veYPzHctX): of the frozen-
# rival arms on adopted replacement inputs whose counted outcome is still a
# failure, those whose own records show the 4 GB container limit reached count
# as real failures (work_replacement_rival_cap_failures). Every other such
# failed arm runs once more on the same terms, under the harness-failed kind;
# its kept roots hold pinned sealed failures, as under the failed-arm kind.
# A sanctioned purged-success rerun that a restart stopped before it sealed
# any outcome also runs once more, under the interrupted kind: its stopped
# root must still exist and hold no terminal evidence at all.
HARNESS_SCHEMA = "ivanka.p1.sanctioned-rerun-harness-failed-arm.v1"
HARNESS_PROOF_SCHEMA = "ivanka.p1.sanctioned-rerun-harness-failed-arm-proof.v1"
INTERRUPTED_SCHEMA = "ivanka.p1.sanctioned-rerun-interrupted-purged-success.v1"
INTERRUPTED_PROOF_SCHEMA = "ivanka.p1.sanctioned-rerun-interrupted-purged-success-proof.v1"
CAP_DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucPYNdd4fc1CL77veYPzHctX",
    "utc": "2026-12-18T19:10:41Z",
    "words": "Count caps, rerun rest",
}
# Founder decision 2026-12-18T20:24:32Z ("Rerun them", main chat message
# cmsg_01HXcEhREUNnAc1NnrFquBuc9BKXq4L2Hitp1ZKvxQQKGz): a frozen-rival arm on an
# adopted replacement input that was granted but never measured, so it has no
# published outcome at all (most were refused for capacity right after the
# grant; others lost the watchdog, failed teardown or lost their folder), runs
# once more. Every matching grant is pinned; each prior root is gone or, if
# listed, holds no terminal outcome; and the publication holds no outcome for
# this rival on this input. That run is the arm's only outcome, so it counts.
NEVER_SCHEMA = "ivanka.p1.sanctioned-rerun-never-measured-arm.v1"
NEVER_PROOF_SCHEMA = "ivanka.p1.sanctioned-rerun-never-measured-arm-proof.v1"
NEVER_DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBuc9BKXq4L2Hitp1ZKvxQQKGz",
    "utc": "2026-12-18T20:24:32Z",
    "words": "Rerun them",
}
# Intent 025 (founder instruction 2026-12-18T23:56:08Z, main chat message
# cmsg_01HXcEhREUNnAc1NnrFquBucFKGt2NaezgTXLt2kdZm1Gr): further grants follow
# one written procedure instead of case-by-case questions. A grant that ended
# in a harness fault counts for nothing and the arm is issued again on the same
# terms; a measured outcome or a proven assembler failure stands; a published
# success whose evidence was lost runs once more, once per loss; an arm gets at most
# PROCEDURE_MAX_GRANTS grants. See docs/intents/025-attempt-rerun-and-counting-procedure.md.
PROCEDURE_SCHEMA = "ivanka.p1.sanctioned-rerun-procedure-025.v1"
PROCEDURE_PROOF_SCHEMA = "ivanka.p1.sanctioned-rerun-procedure-025-proof.v1"
PROCEDURE_DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucFKGt2NaezgTXLt2kdZm1Gr",
    "utc": "2026-12-18T23:56:08Z",
    "words": "don't ask me these questions. instead let's make sure that the "
             "decision procedure is well specified.",
    "intent": "025",
}
PROCEDURE_MAX_GRANTS = 5
RERUN_SCHEMAS = {PURGED_SCHEMA: (PURGED_PROOF_SCHEMA, PURGED_DECISION),
                 UNSEALED_SCHEMA: (UNSEALED_PROOF_SCHEMA, UNSEALED_DECISION),
                 FAILED_SCHEMA: (FAILED_PROOF_SCHEMA, FAILED_DECISION),
                 HARNESS_SCHEMA: (HARNESS_PROOF_SCHEMA, CAP_DECISION),
                 INTERRUPTED_SCHEMA: (INTERRUPTED_PROOF_SCHEMA, CAP_DECISION),
                 NEVER_SCHEMA: (NEVER_PROOF_SCHEMA, NEVER_DECISION),
                 PROCEDURE_SCHEMA: (PROCEDURE_PROOF_SCHEMA, PROCEDURE_DECISION)}
# Kinds that may list prior roots which still exist but hold no terminal outcome.
STOPPED_KINDS = frozenset({INTERRUPTED_SCHEMA, NEVER_SCHEMA})
# Kinds that bind a published failure and may keep pinned sealed failures.
FAILED_KINDS = frozenset({FAILED_SCHEMA, HARNESS_SCHEMA})
# The covered-stage table the rival-only unmapped estimator reads.
WEIGHT_TABLE = "nuc.csv"
DEFAULT_PUBLICATION = Path("/workspace/ivanka-version-publication-registry")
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
# Recorded errors that show the assembler itself ended the grant under the
# fixed contract (intent 025 "assembler failure"): the 4 GB limit seen by the
# guard or the kernel, and the contract wall-time limit. A failure that shows
# none of these, and no non-zero assembler exit, is a harness fault.
ASSEMBLER_FAILURES = frozenset({"observed_rss_limit", "wall_limit", "oom_killed",
                                "memory_limit", "cgroup_oom"})


def _assembler_failure(record):
    error = record.get("error")
    exit_code = record.get("exit_code")
    return (error in ASSEMBLER_FAILURES or record.get("oom_kill") is True
            or (type(exit_code) is int and exit_code != 0))
SIGKILL_EXITS = (137, -9)


def _external_kill(record):
    """A kept seal whose container was killed (SIGKILL) while its own complete kernel
    accounting shows no out-of-memory kill: the records do not show the assembler
    caused the failure, so intent 025 classes it as a harness fault."""
    failure = record.get("failure") or {}
    if failure.get("exit_code") not in SIGKILL_EXITS or failure.get("error") in ASSEMBLER_FAILURES:
        return False
    accounting = (record.get("candidate") or {}).get("kernel_accounting") or {}
    events = (accounting.get("cgroup") or {}).get("memory.events")
    if accounting.get("status") != "complete" or not isinstance(events, str):
        return False
    counts = dict(line.split() for line in events.splitlines() if len(line.split()) == 2)
    return counts.get("oom_kill") == "0" and counts.get("oom") == "0"


# A wall-time failure counts as the assembler's only when the run's own kernel
# accounting shows it was working (2026-12-29 founder decision, "Adopt the
# rule"). When its processor time is under a tenth of the time limit and the
# disk held the whole run up (io.pressure "full") over a quarter of the limit,
# the machine starved it: a harness fault, reissued under rule 3. The same rule
# applies to Ivanka and every rival; a run with no complete accounting keeps
# its count.
STARVED_CPU_SHARE = 0.10
STARVED_IO_SHARE = 0.25


def _counter(text, pattern):
    match = re.search(pattern, text) if isinstance(text, str) else None
    return int(match.group(1)) if match else None


def _wall_limit_seconds(argv):
    if not isinstance(argv, list):
        return None
    values = [argv[i + 1] for i, item in enumerate(argv[:-1]) if item == "--timeout"]
    if len(values) != 1 or not isinstance(values[0], str) or not values[0].isdigit():
        return None
    return int(values[0]) or None


def _starved_wall_limit(record):
    """A kept seal that ended at the wall-time limit while its own complete kernel
    accounting shows the machine, not the assembler, used the time."""
    failure = record.get("failure") or {}
    candidate = record.get("candidate") or {}
    if (failure.get("error") != "wall_limit" or failure.get("exit_code") is not None
            or candidate.get("oom_kill") is True):
        return False
    accounting = candidate.get("kernel_accounting") or {}
    cgroup = accounting.get("cgroup") or {}
    events = cgroup.get("memory.events")
    limit = _wall_limit_seconds(candidate.get("argv"))
    cpu = _counter(cgroup.get("cpu.stat"), r"(?m)^usage_usec (\d+)$")
    stall = _counter(cgroup.get("io.pressure"), r"(?m)^full avg10=\S+ avg60=\S+ avg300=\S+ total=(\d+)$")
    if (accounting.get("status") != "complete" or not isinstance(events, str)
            or limit is None or cpu is None or stall is None):
        return False
    counts = dict(line.split() for line in events.splitlines() if len(line.split()) == 2)
    return (counts.get("oom_kill") == "0" and counts.get("oom") == "0"
            and cpu < STARVED_CPU_SHARE * limit * 1_000_000
            and stall > STARVED_IO_SHARE * limit * 1_000_000)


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
    _require(isinstance(doc, dict) and doc.get("schema") in (SCHEMA, *RERUN_SCHEMAS),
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
    _require(doc.get("schema") == SCHEMA,
             "sanctioned retry authorization kind differs")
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


def _pinned_grants(doc):
    pinned = doc.get("prior_grants")
    _require(isinstance(pinned, list) and pinned
             and all(isinstance(g, dict) and set(g) == {"id", "sha256", "evidence_root"}
                     and all(isinstance(g[k], str) for k in g)
                     and SHA.fullmatch(g["id"]) and SHA.fullmatch(g["sha256"])
                     for g in pinned)
             and len({g["id"] for g in pinned}) == len(pinned),
             "sanctioned rerun prior grant set is malformed")
    return pinned


def accepts_purged(doc, matches):
    """The pinned set must be exactly every matching historical grant."""
    pinned = _pinned_grants(doc)
    return ({(g["id"], g["sha256"]) for g in pinned}
            == {(identity, pin) for identity, pin, *_ in matches}
            and len(pinned) == len(matches))


def _published(doc, bindings, publication):
    """Re-read the published success that the purged root once produced."""
    published = _mapping(doc.get("published"), "sanctioned rerun publication differs")
    evidence = published.get("evidence_sha256")
    _require(isinstance(evidence, str) and SHA.fullmatch(evidence),
             "sanctioned rerun publication differs")
    path = Path(publication) / "raw-multitruth" / (evidence + ".json")
    _require(path.is_file() and not path.is_symlink(),
             "sanctioned rerun published evidence is missing")
    try:
        record = json.loads(path.read_bytes())
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("sanctioned rerun published evidence is unreadable") from exc
    record = _mapping(record, "sanctioned rerun published evidence is unreadable")
    score = record.get("score")
    _require(record.get("evidence_sha256") == evidence
             and record.get("tool") == bindings["calibration_rival"].get("tool")
             and record.get("identity") == bindings.get("image")
             and published.get("identity") == bindings.get("image")
             and record.get("alias") == published.get("canonical_alias")
             and record.get("input_sha256") == published.get("input_sha256")
             and isinstance(score, (int, float)) and not isinstance(score, bool)
             and math.isfinite(score)
             and isinstance(record.get("per_truth"), dict) and record["per_truth"],
             "sanctioned rerun published success differs")
    return {"evidence_sha256": evidence, "canonical_alias": record["alias"],
            "input_sha256": record["input_sha256"], "identity": record["identity"],
            "evidence_file_sha256": file_sha256(path)}


def _unsealed_seal(doc, root, case):
    """The kept root's terminal seal is sealed and does not pin the table."""
    expected = _mapping(doc.get("published_root"),
                        "sanctioned rerun kept evidence root differs")
    path = Path(root)
    _require(path.is_absolute() and path.resolve() == path
             and path.is_dir() and not path.is_symlink()
             and expected.get("evidence_root") == root,
             "sanctioned rerun kept evidence root differs")
    seal = path / case / "terminal_evidence.json"
    _require(seal.is_file() and not seal.is_symlink()
             and file_sha256(seal) == expected.get("terminal_evidence_sha256"),
             "sanctioned rerun kept terminal seal differs")
    try:
        record = json.loads(seal.read_bytes())
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("sanctioned rerun kept terminal seal is unreadable") from exc
    record = _mapping(record, "sanctioned rerun kept terminal seal is unreadable")
    outputs = _mapping(_mapping(record.get("metrics"),
                                "sanctioned rerun kept terminal seal is unreadable"
                                ).get("outputs"),
                       "sanctioned rerun kept terminal seal is unreadable")
    _require(record.get("sealed") is True and "conseq.csv" in outputs,
             "sanctioned rerun kept attempt is not a sealed success")
    _require(WEIGHT_TABLE not in outputs,
             "sanctioned rerun kept seal already pins the weight table")
    return {"evidence_root": root, "terminal_evidence_sha256": file_sha256(seal)}


def _failed_seal(root, case, pin):
    """A kept prior root holds exactly its pinned, sealed terminal failure."""
    path = Path(root)
    _require(path.is_absolute() and path.resolve() == path
             and path.is_dir() and not path.is_symlink(),
             "sanctioned rerun kept evidence root differs")
    seal = path / case / "terminal_evidence.json"
    _require(seal.is_file() and not seal.is_symlink() and file_sha256(seal) == pin,
             "sanctioned rerun kept terminal seal differs")
    try:
        record = json.loads(seal.read_bytes())
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("sanctioned rerun kept terminal seal is unreadable") from exc
    record = _mapping(record, "sanctioned rerun kept terminal seal is unreadable")
    failure = record.get("failure")
    _require(record.get("sealed") is True and isinstance(failure, dict)
             and isinstance(failure.get("error"), str) and failure["error"].strip(),
             "sanctioned rerun kept attempt is not a sealed failure")
    return {"evidence_root": root, "terminal_evidence_sha256": pin,
            "error": failure["error"]}


def _interrupted_root(root, case):
    """A stopped rerun root still exists and sealed no outcome anywhere."""
    path = Path(root)
    _require(path.is_absolute() and path.resolve() == path
             and path.is_dir() and not path.is_symlink(),
             "sanctioned rerun interrupted evidence root differs")
    sealed = [str(item.relative_to(path)) for item in path.rglob("*")
              if item.name in ("terminal_evidence.json", "terminal_summary.json")]
    _require(not sealed, "sanctioned rerun interrupted root holds a terminal outcome")
    return {"evidence_root": root, "case": case}


def _published_failure(doc, bindings, publication):
    """Re-read the published failure from the publisher's ready readbacks."""
    published = _mapping(doc.get("published"), "sanctioned rerun publication differs")
    wanted = {"canonical_alias": published.get("canonical_alias"),
              "input_sha256": published.get("input_sha256"),
              "evidence_sha256": published.get("evidence_sha256"),
              "outcome": "failure"}
    _require(all(isinstance(v, str) for v in wanted.values())
             and SHA.fullmatch(wanted["evidence_sha256"])
             and SHA.fullmatch(wanted["input_sha256"])
             and published.get("outcome") == "failure"
             and published.get("identity") == bindings.get("image"),
             "sanctioned rerun publication differs")
    tool = bindings["calibration_rival"].get("tool")
    found = set()
    ready = Path(publication) / "ready"
    for path in sorted(ready.glob("*.json")) if ready.is_dir() else ():
        try:
            versions = json.loads(path.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for version in versions if isinstance(versions, list) else ():
            if not (isinstance(version, dict) and version.get("tool") == tool
                    and version.get("identity") == bindings.get("image")):
                continue
            for item in version.get("cases", []):
                if isinstance(item, dict) and all(item.get(k) == v for k, v in wanted.items()):
                    found.add(path.name)
    _require(found, "sanctioned rerun published failure differs")
    return dict(wanted, identity=bindings["image"], readbacks=sorted(found))


def _unpublished(doc, bindings, publication):
    """The publisher's ready readbacks hold no outcome for this rival on this input."""
    wanted = _mapping(doc.get("unpublished"), "sanctioned rerun publication differs")
    alias, variant = wanted.get("canonical_alias"), wanted.get("input_sha256")
    _require(set(wanted) == {"identity", "canonical_alias", "input_sha256"}
             and isinstance(alias, str) and alias
             and isinstance(variant, str) and SHA.fullmatch(variant)
             and wanted.get("identity") == bindings.get("image"),
             "sanctioned rerun publication differs")
    tool = bindings["calibration_rival"].get("tool")
    ready = Path(publication) / "ready"
    _require(ready.is_dir(), "sanctioned rerun publication readbacks are missing")
    for path in sorted(ready.glob("*.json")):
        try:
            versions = json.loads(path.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for version in versions if isinstance(versions, list) else ():
            if not (isinstance(version, dict) and version.get("tool") == tool
                    and version.get("identity") == bindings.get("image")):
                continue
            for item in list(version.get("cases", [])) + list(version.get("other_attempts", [])):
                _require(not (isinstance(item, dict) and item.get("canonical_alias") == alias
                              and item.get("input_sha256") == variant),
                         "sanctioned rerun arm already has a published outcome")
    return dict(wanted)


def _counted_outcome(arm, bindings, publication):
    """The arm's counted published outcome, after pinned counted reruns, or None."""
    # Readbacks may each hold part of a version, so the pinned counting table
    # is applied per arm: a pinned rerun counts in place of the primary case.
    from benchmarks.purged_reruns import COUNTED_PURGED_RERUNS
    pins = {(identity, alias): pin for (identity, _cohort, alias), pin
            in COUNTED_PURGED_RERUNS.items()}
    tool = bindings["calibration_rival"].get("tool")
    ready = Path(publication) / "ready"
    _require(ready.is_dir(), "sanctioned rerun publication readbacks are missing")
    found = set()
    for path in sorted(ready.glob("*.json")):
        try:
            versions = json.loads(path.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for version in versions if isinstance(versions, list) else ():
            if not (isinstance(version, dict) and version.get("tool") == tool
                    and version.get("identity") == bindings.get("image")):
                continue
            pin = pins.get((version.get("identity"), arm["canonical_alias"]))
            pool = (list(version.get("cases", [])) + list(version.get("other_attempts", []))
                    if pin is not None else version.get("cases", []))
            for item in pool:
                if (isinstance(item, dict) and item.get("canonical_alias") == arm["canonical_alias"]
                        and item.get("input_sha256") == arm["input_sha256"]
                        and (pin is None or item.get("evidence_sha256")
                             == pin["counted_evidence_sha256"])):
                    found.add((item.get("evidence_sha256"), item.get("outcome")))
    _require(len(found) <= 1, "procedure counted outcome is ambiguous")
    return next(iter(found), None)


def _published_outcomes(arm, bindings, publication):
    """Every published outcome of this rival image on this arm's exact input."""
    tool = bindings["calibration_rival"].get("tool")
    ready = Path(publication) / "ready"
    _require(ready.is_dir(), "sanctioned rerun publication readbacks are missing")
    found = set()
    for path in sorted(ready.glob("*.json")):
        try:
            versions = json.loads(path.read_bytes())
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        for version in versions if isinstance(versions, list) else ():
            if not (isinstance(version, dict) and version.get("tool") == tool
                    and version.get("identity") == bindings.get("image")):
                continue
            for item in list(version.get("cases", [])) + list(version.get("other_attempts", [])):
                if (isinstance(item, dict) and item.get("canonical_alias") == arm["canonical_alias"]
                        and item.get("input_sha256") == arm["input_sha256"]):
                    found.add((item.get("evidence_sha256"), item.get("outcome")))
    return found


# Launcher rows for a controller that raised; never an assembler outcome.
CONTROLLER_FAULTS = frozenset({"controller_error", "controller_storage_error",
                               "controller_infrastructure_error"})


def _controller_fault_before_root(path, case, pinned):
    """A kept grant whose controller raised before it created its root.

    The launcher writes ``<out>/<case>/result`` only once the controller runs;
    a controller that raised first leaves its home (preflight check and log)
    and the campaign's pinned summary row, and no outcome anywhere."""
    home = path.parent
    summary = home.parent / "controller-summary.json"
    _require(path.name == "result" and home.name == case
             and home.is_dir() and not home.is_symlink()
             and summary.is_file() and not summary.is_symlink()
             and file_sha256(summary) == pinned,
             "procedure prior controller summary differs")
    rows = _mapping(json.loads(summary.read_bytes()), "procedure prior summary is unreadable")
    mine = [r for r in rows.get("controllers", []) if isinstance(r, dict) and r.get("case") == case]
    _require(len(mine) == 1 and mine[0].get("status") in CONTROLLER_FAULTS,
             "procedure prior grant is not a harness fault")
    _require(not any(item.name in ("terminal_evidence.json", "terminal_summary.json",
                                   "summary.json", "results.jsonl")
                     for item in home.rglob("*")),
             "procedure prior root holds a terminal outcome")
    return {"evidence_root": str(path), "class": "harness_fault",
            "error": mine[0]["status"], "controller_summary_sha256": pinned}


def _procedure_root(root, case, pinned):
    """Classify one prior root still present: a harness fault or refuse."""
    path = Path(root)
    _require(path.is_absolute() and not path.is_symlink(),
             "procedure prior evidence root is unsafe")
    if not path.exists():
        return _controller_fault_before_root(path, case, pinned)
    _require(path.resolve() == path and path.is_dir(),
             "procedure prior evidence root is unsafe")
    seal = path / case / "terminal_evidence.json"
    ledger = path / "results.jsonl"
    if seal.exists() or seal.is_symlink():
        _require(seal.is_file() and not seal.is_symlink() and file_sha256(seal) == pinned,
                 "procedure prior terminal seal differs")
        record = _mapping(json.loads(seal.read_bytes()), "procedure prior seal is unreadable")
        failure = record.get("failure")
        _require(record.get("sealed") is True and isinstance(failure, dict),
                 "procedure prior grant has a measured outcome")
        _require(not _assembler_failure(failure) or _external_kill(record)
                 or _starved_wall_limit(record),
                 "procedure prior grant is not a harness fault")
        return {"evidence_root": root, "class": "harness_fault",
                "error": str(failure.get("error")), "terminal_evidence_sha256": pinned}
    _require(not any(item.name in ("terminal_evidence.json", "terminal_summary.json", "summary.json")
                     for item in path.rglob("*")),
             "procedure prior root holds a terminal outcome")
    if not ledger.exists() and not ledger.is_symlink():
        # Stopped before its ledger row: prepared, never run to any outcome.
        manifest = path / "prepared_manifest.json"
        _require(manifest.is_file() and not manifest.is_symlink() and file_sha256(manifest) == pinned,
                 "procedure prior attempt pin differs")
        return {"evidence_root": root, "class": "harness_fault",
                "error": "stopped_before_ledger", "prepared_manifest_sha256": pinned}
    _require(ledger.is_file() and not ledger.is_symlink() and file_sha256(ledger) == pinned,
             "procedure prior attempt pin differs")
    rows = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    _require(len(rows) == 1, "procedure prior attempt is not a singleton")
    result = _mapping(rows[0].get("result"), "procedure prior attempt is unreadable")
    guard = _mapping(rows[0].get("guard"), "procedure prior attempt is unreadable")
    _require(guard.get("status") == "fail_closed" and result.get("status") == "failed"
             and not _assembler_failure(result)
             and result.get("score") is None and result.get("per_truth") in ({}, None),
             "procedure prior grant is not a harness fault")
    return {"evidence_root": root, "class": "harness_fault",
            "error": result["error"], "results_jsonl_sha256": pinned}


def verify_procedure(doc, matches, bindings, *, case, now, publication=DEFAULT_PUBLICATION):
    """Verify one further grant under intent 025 from the arm's own records."""
    _require(doc.get("schema") == PROCEDURE_SCHEMA,
             "sanctioned retry authorization kind differs")
    _expiry(doc, now)
    _require(doc.get("decision") == PROCEDURE_DECISION, "sanctioned rerun founder decision differs")
    _require(doc.get("case") == case, "sanctioned retry case differs")
    _require(doc.get("rival") == bindings.get("calibration_rival"), "sanctioned retry rival differs")
    _require(accepts_purged(doc, matches), "sanctioned rerun prior grant set differs")
    _require(len(matches) < PROCEDURE_MAX_GRANTS, "procedure grant bound reached")
    arm = _mapping(doc.get("arm"), "procedure arm differs")
    _require(set(arm) == {"identity", "canonical_alias", "input_sha256"}
             and arm.get("identity") == bindings.get("image")
             and isinstance(arm.get("canonical_alias"), str) and arm["canonical_alias"]
             and isinstance(arm.get("input_sha256"), str) and SHA.fullmatch(arm["input_sha256"]),
             "procedure arm differs")
    kept = doc.get("kept_roots", {})
    _require(isinstance(kept, dict) and all(isinstance(k, str) and isinstance(v, str)
                                            and SHA.fullmatch(v) for k, v in kept.items()),
             "procedure kept evidence root differs")
    records = {identity: grant for identity, _pin, grant in matches}
    roots, classes, class_ids = set(), [], []
    for pinned in _pinned_grants(doc):
        grant = records[pinned["id"]]
        root = grant.get("evidence_root")
        _require(isinstance(root, str) and root == pinned["evidence_root"]
                 and grant.get("cases_sha256") == bindings.get("cases_sha256")
                 and grant.get("calibration_rival") == bindings.get("calibration_rival"),
                 "sanctioned rerun prior grant binding differs")
        roots.add(root)
        if root in kept:
            classes.append(_procedure_root(root, case, kept[root]))
        else:
            _require(not Path(root).exists() and not Path(root).is_symlink(),
                     "sanctioned rerun prior evidence root still exists")
            classes.append({"evidence_root": root, "class": "gone"})
        class_ids.append(pinned["id"])
    _require(set(kept) <= roots, "procedure kept evidence root differs")
    _require(bindings.get("evidence_root") not in roots,
             "sanctioned retry must use a fresh evidence root")
    published = _published_outcomes(arm, bindings, publication)
    counted = _counted_outcome(arm, bindings, publication)
    _require(counted is None or counted[1] in ("success", "failure"),
             "procedure published outcome differs")
    if counted is None:
        _require(not published, "procedure published outcome is not counted")
        reason = "never_measured"
    elif counted[1] == "success":
        # Evidence lost: each loss of a counted outcome's evidence gets one
        # rerun (2026-12-29 founder decision, "Yes to both"). Every gone root
        # held an outcome that was lost, except one that a later pinned
        # grant's own proof shows left the arm without a counted success (it
        # was reissued as never measured or as a harness-fault failure).
        # Every earlier loss must already have had its rerun, so exactly one
        # loss, the counted success's, is unanswered. Grants that ended in
        # harness faults count for nothing (rule 3).
        faulted = {i for c, i in zip(classes, class_ids) if c["class"] == "harness_fault"}
        pinned_grants = _pinned_grants(doc)
        empty = _proven_without_success(records, pinned_grants, case=case,
                                        tool=bindings["calibration_rival"]["tool"],
                                        faulted=faulted)
        losses = sum(c["class"] == "gone" and i not in empty
                     for c, i in zip(classes, class_ids))
        answered = len(_success_reruns(records, pinned_grants, faulted))
        _require(losses == answered + 1
                 and all(c["class"] in ("gone", "harness_fault") for c in classes),
                 "procedure published success is not one unanswered evidence loss")
        reason = "evidence_lost"
    else:
        # A counted failure whose kept root shows an assembler failure was
        # refused above; one with no surviving record shows no assembler cause.
        reason = "counted_failure_harness_fault"
    return {"schema": PROCEDURE_PROOF_SCHEMA, "case": case,
            "rival": bindings["calibration_rival"]["tool"], "decision": PROCEDURE_DECISION,
            "prior_grants": [{"id": g["id"], "sha256": g["sha256"]} for g in _pinned_grants(doc)],
            "arm": dict(arm), "published": sorted([list(x) for x in published]),
            "counted": None if counted is None else list(counted),
            "prior_classes": classes, "reason": reason,
            "authorization_sha256": doc["authorization_sha256"], "expires_utc": doc["expires_utc"]}


def _success_reruns(records, pinned, faulted=frozenset()):
    """Pinned grant ids that were issued to rerun a counted success whose
    evidence was lost (a rule-4 rerun or a purged-success kind), leaving out
    any whose own kept root shows a harness fault: that run produced no
    outcome (rule 3), so the loss it answered is still unanswered."""
    kinds = {PURGED_PROOF_SCHEMA, UNSEALED_PROOF_SCHEMA, INTERRUPTED_PROOF_SCHEMA}
    found = set()
    for item in pinned:
        proof = records[item["id"]].get("sanctioned_retry")
        if not isinstance(proof, dict) or item["id"] in faulted:
            continue
        schema = proof.get("schema")
        if schema in kinds or (schema == PROCEDURE_PROOF_SCHEMA
                               and proof.get("reason") == "evidence_lost"):
            found.add(item["id"])
    return found


def _proven_without_success(records, pinned, *, case, tool, faulted=frozenset()):
    """Prior grant ids that a later pinned grant's sealed proof shows ended with
    no counted success: that grant was itself issued because the arm was never
    measured (the never-measured-arm kind) or because its counted outcome was a
    harness-fault failure (this procedure), so the grants it pinned produced no
    success that could have been lost.

    It only ever loosens rule 4 for grants the proof pins exactly (id and file
    digest) and for this case and rival. A proof that covers a grant issued to
    rerun a success (an unfaulted rule-4 rerun or a purged-success kind) is
    ignored: a success existed before that rerun, so the proof cannot show the
    arm was never measured."""
    shas = {item["id"]: item["sha256"] for item in pinned}
    reruns = _success_reruns(records, pinned, faulted)
    empty = set()
    for item in pinned:
        proof = records[item["id"]].get("sanctioned_retry")
        if not isinstance(proof, dict):
            continue
        schema = proof.get("schema")
        never = ((schema == NEVER_PROOF_SCHEMA and isinstance(proof.get("unpublished"), dict))
                 or (schema == PROCEDURE_PROOF_SCHEMA
                     and proof.get("reason") in ("never_measured", "counted_failure_harness_fault")))
        prior = proof.get("prior_grants")
        if not (never and proof.get("case") == case and proof.get("rival") == tool
                and isinstance(prior, list) and prior):
            continue
        ids = [g.get("id") for g in prior if isinstance(g, dict)]
        if (len(ids) == len(prior) and item["id"] not in ids and not set(ids) & reruns
                and all(shas.get(g["id"]) == g.get("sha256") for g in prior)):
            empty |= set(ids)
    return empty


def verify_purged(doc, matches, bindings, *, case, now,
                  publication=DEFAULT_PUBLICATION):
    """Verify one rerun of a published success whose evidence was purged.

    The unsealed-table kind instead keeps the published grant's root, whose
    sealed terminal evidence is pinned and lacks the reliability-weight table.
    The failed-arm kind binds a published failure instead of a success; any
    prior root still present must be listed in ``kept_roots`` with the pin of
    its sealed terminal failure.

    Every matching historical grant is pinned and its whole evidence root is
    gone; one of them produced the still-published success, which binds the
    same rival, plan, image and source as the new grant. A later rerun adds a
    grant outside the pinned set, so this authorization works exactly once.
    """
    kind = doc.get("schema")
    _require(kind in RERUN_SCHEMAS, "sanctioned retry authorization kind differs")
    if kind == PROCEDURE_SCHEMA:
        return verify_procedure(doc, matches, bindings, case=case, now=now,
                                publication=publication)
    proof_schema, decision = RERUN_SCHEMAS[kind]
    _expiry(doc, now)
    _require(doc.get("decision") == decision,
             "sanctioned rerun founder decision differs")
    _require(doc.get("case") == case, "sanctioned retry case differs")
    _require(doc.get("rival") == bindings.get("calibration_rival"),
             "sanctioned retry rival differs")
    _require(accepts_purged(doc, matches),
             "sanctioned rerun prior grant set differs")
    records = {identity: grant for identity, _pin, grant in matches}
    never = kind == NEVER_SCHEMA
    source = doc.get("published_grant_id")
    _require((source is None and "published" not in doc) if never else source in records,
             "sanctioned rerun published grant differs")
    _require(never or "unpublished" not in doc, "sanctioned rerun publication differs")
    kept = None
    roots = set()
    kept_roots = doc.get("kept_roots", {}) if kind in FAILED_KINDS else {}
    _require(isinstance(kept_roots, dict)
             and all(isinstance(k, str) and isinstance(v, str) and SHA.fullmatch(v)
                     for k, v in kept_roots.items())
             and (kind in FAILED_KINDS or "kept_roots" not in doc),
             "sanctioned rerun kept evidence root differs")
    stopped = doc.get("interrupted_roots", []) if kind in STOPPED_KINDS else []
    _require(isinstance(stopped, list) and all(isinstance(r, str) for r in stopped)
             and len(set(stopped)) == len(stopped)
             and (bool(stopped) if kind == INTERRUPTED_SCHEMA
                  else never or "interrupted_roots" not in doc),
             "sanctioned rerun interrupted evidence root differs")
    kept_failures, interrupted = [], []
    for pinned in _pinned_grants(doc):
        grant = records[pinned["id"]]
        root = grant.get("evidence_root")
        _require(isinstance(root, str) and root == pinned["evidence_root"]
                 and grant.get("cases_sha256") == bindings.get("cases_sha256")
                 and grant.get("calibration_rival") == bindings.get("calibration_rival"),
                 "sanctioned rerun prior grant binding differs")
        path = Path(root)
        if kind == UNSEALED_SCHEMA and pinned["id"] == source:
            kept = _unsealed_seal(doc, root, case)
        elif root in kept_roots:
            kept_failures.append(_failed_seal(root, case, kept_roots[root]))
        elif root in stopped:
            interrupted.append(_interrupted_root(root, case))
        else:
            _require(path.is_absolute() and not path.exists() and not path.is_symlink(),
                     "sanctioned rerun prior evidence root still exists")
        roots.add(root)
    _require((kept is not None) == (kind == UNSEALED_SCHEMA)
             and set(kept_roots) <= roots and set(stopped) <= roots,
             "sanctioned rerun kept evidence root differs")
    _require(bindings.get("evidence_root") not in roots,
             "sanctioned retry must use a fresh evidence root")
    if never:
        proof = {"schema": proof_schema, "case": case,
                 "rival": bindings["calibration_rival"]["tool"],
                 "decision": decision,
                 "prior_grants": [{"id": g["id"], "sha256": g["sha256"]}
                                  for g in _pinned_grants(doc)],
                 "unpublished": _unpublished(doc, bindings, publication),
                 "interrupted": interrupted,
                 "authorization_sha256": doc["authorization_sha256"],
                 "expires_utc": doc["expires_utc"]}
        return proof
    grant = records[source]
    _require(grant.get("calibration_plan_sha256") == bindings.get("calibration_plan_sha256")
             and grant.get("image") == bindings.get("image")
             and grant.get("source_commit") == bindings.get("source_commit"),
             "sanctioned rerun published grant binding differs")
    published = (_published_failure(doc, bindings, publication) if kind in FAILED_KINDS
                 else _published(doc, bindings, publication))
    proof = {"schema": proof_schema, "case": case,
             "rival": bindings["calibration_rival"]["tool"],
             "decision": decision,
             "prior_grants": [{"id": g["id"], "sha256": g["sha256"]}
                              for g in _pinned_grants(doc)],
             "published_grant_id": source, "published": published,
             "authorization_sha256": doc["authorization_sha256"],
             "expires_utc": doc["expires_utc"]}
    if kept is not None:
        proof["kept"] = kept
    if kind in FAILED_KINDS:
        proof["kept_failures"] = kept_failures
    if kind == INTERRUPTED_SCHEMA:
        proof["interrupted"] = interrupted
    return proof


class SanctionedRetry:
    """One pinned authorization, verified under the caller's slot lock."""

    def __init__(self, path, pin, *, case, no_spawn=None,
                 inspect_absent=None, now=time.time,
                 publication=DEFAULT_PUBLICATION):
        self.path, self.pin, self.case = Path(path), pin, case
        self.no_spawn, self.inspect_absent = no_spawn, inspect_absent
        self.now, self.publication = now, Path(publication)

    def accepts(self, matches):
        """Whether this authorization speaks for exactly these prior grants."""
        doc = load(self.path, self.pin)
        if doc["schema"] in RERUN_SCHEMAS:
            return accepts_purged(doc, matches)
        return len(matches) == 1

    def verify_matches(self, matches, bindings):
        doc = load(self.path, self.pin)
        if doc["schema"] in RERUN_SCHEMAS:
            return verify_purged(doc, matches, bindings, case=self.case,
                                 now=self.now(), publication=self.publication)
        _require(len(matches) == 1, "sanctioned retry prior grant set differs")
        return self.verify(matches[0], bindings)

    def verify(self, match, bindings):
        return verify(load(self.path, self.pin), match, bindings,
                      case=self.case, now=self.now(),
                      no_spawn=self.no_spawn,
                      inspect_absent=self.inspect_absent)
