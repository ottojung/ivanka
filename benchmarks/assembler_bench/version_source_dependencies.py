"""Read-only metadata dependency coverage for version publication requests.

Check explicit digest-bound metadata and executable dependencies. Observed
directories are never declared replayable. This is not terminal readback,
an exhaustive transitive data audit, or a storage-retirement authorization.
"""
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import stat

from . import version_publication as v

MAX_METADATA_BYTES = 16 * 1024 * 1024


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


class Checks:
    def __init__(self):
        self.rows = {}
        self.documents = {}

    def pinned(self, role, path, pin, *, document=False):
        key = (role, str(path), str(pin), document)
        if key in self.rows:
            return self.documents.get(key)
        status = "invalid_binding"
        doc = None
        try:
            p = v._source_path(path, pin)
            if not p.exists() and not p.is_symlink():
                status = "missing"
            else:
                fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                try:
                    before = os.fstat(fd)
                    v.require(stat.S_ISREG(before.st_mode), "dependency is not a regular file")
                    with os.fdopen(fd, "rb", closefd=False) as stream:
                        if document:
                            v.require(before.st_size <= MAX_METADATA_BYTES, "metadata size exceeded")
                            raw = stream.read(MAX_METADATA_BYTES+1)
                            v.require(len(raw) <= MAX_METADATA_BYTES, "metadata size exceeded")
                            digest = hashlib.sha256(raw).hexdigest()
                        else:
                            digest = hashlib.file_digest(stream, "sha256").hexdigest()
                        after = os.fstat(fd)
                finally:
                    os.close(fd)
                v.require(p.resolve() == p and
                          identity(before) == identity(after) == identity(p.lstat()),
                          "dependency changed during observation")
                if digest != pin:
                    status = "digest_mismatch"
                else:
                    status = "verified"
                    if document:
                        doc = json.loads(raw)
                        if not isinstance(doc, dict):
                            status, doc = "invalid_metadata", None
        except (OSError, ValueError, TypeError, RuntimeError):
            if status == "verified":
                status = "invalid_metadata"
            elif isinstance(path, (str, Path)) and Path(path).is_absolute() and isinstance(pin, str):
                # Includes unsafe paths, unreadable files and drift. Do not
                # convert these into absent evidence or a successful hash.
                status = "unavailable_or_invalid"
            doc = None
        self.rows[key] = status
        if doc is not None:
            self.documents[key] = doc
        return doc

    def pair(self, role, row, path_key, pin_key, *, document=False):
        return self.pinned(role, row.get(path_key), row.get(pin_key), document=document)

    def directory(self, role, path):
        key = (role, str(path), "", False)
        if key in self.rows:
            return
        try:
            p = Path(path)
            v.require(p.is_absolute() and p.resolve() == p and not p.is_symlink(),
                      "unsafe dependency directory")
            status = "present_unverified" if p.is_dir() else (
                "missing" if not p.exists() else "invalid_binding")
        except (OSError, ValueError, TypeError, RuntimeError):
            status = "unavailable_or_invalid"
        self.rows[key] = status

    def summary(self, *, structure_error=False):
        by_role = defaultdict(Counter)
        for (role, _, _, _), status in self.rows.items():
            by_role[role][status] += 1
        return {"scope": "explicit_metadata_and_executable_dependencies",
                "statuses": dict(Counter(self.rows.values())),
                "by_role": {k:dict(x) for k,x in sorted(by_role.items())},
                "manifest_structure_error": structure_error,
                "full_replay_verified": False,
                "deletion_authorized": False}


def overlay(checks, doc):
    for item in doc["plans"]:
        plan = checks.pair("overlay_plan",item,"path","sha256",document=True)
        if plan is None:
            continue
        checks.pair("overlay_artifact",plan,"artifact_path","artifact_sha256")
        if "calibration_plan_path" in plan or "calibration_plan_sha256" in plan:
            checks.pair("calibration_plan",plan,"calibration_plan_path","calibration_plan_sha256")
        checks.directory("overlay_evidence_root",plan.get("evidence_root"))


def selected(checks, doc):
    inv = checks.pair("selected_inventory",doc,"inventory_path","inventory_sha256",document=True)
    if inv is not None:
        for row in inv["replacement_candidate_cases"]:
            checks.pair("calibration_plan",row,"plan_path","plan_sha256")
            checks.directory("candidate_input_root",row.get("candidate_root"))
        for row in inv["replacement_rival_completed"]:
            root = Path(row["evidence_root"])
            checks.pinned("existing_rival_case",root/"case.json",row.get("case_sha256"))
            checks.pinned("existing_rival_terminal",root/"terminal_evidence.json",row.get("terminal_sha256"))
    for item in doc["calibration_readbacks"]:
        checks.pair("calibration_readback",item,"path","sha256")
    for path in doc["original_batches"]:
        checks.directory("original_batch_root",path)
    for lane in doc["lanes"]:
        plan = checks.pair("selected_lane_plan",lane,"plan_path","plan_sha256",document=True)
        checks.directory("selected_lane_root",lane.get("out"))
        if plan is None:
            continue
        for batch in plan["batches"]:
            checks.pair("lane_runner",batch,"runner_path","runner_sha256")
            checks.pair("lane_receipt",batch,"receipt_path","receipt_sha256")
            if batch["kind"] == "replacement":
                checks.pair("calibration_plan",batch,"plan_path","plan_sha256")


def inspect(req, doc, *, checks=None):
    checks = Checks() if checks is None else checks
    bad = False
    try:
        kind = req["kind"]
        if kind == "overlay":
            overlay(checks, doc)
        elif kind == "selected":
            selected(checks, doc)
        elif kind == "frozen-calibration":
            checks.pair("calibration_campaign",doc,"campaign_path","campaign_sha256")
            checks.pair("calibration_plan",doc,"plan_path","plan_sha256")
        elif kind == "core-campaign":
            checks.pair("core_campaign",doc,"campaign_path","campaign_sha256")
        elif kind == "core-calibration":
            checks.pair("core_campaign",doc,"campaign_path","campaign_sha256")
            checks.pair("calibration_plan",doc,"plan_path","plan_sha256")
        elif kind == "physical-pair":
            v.require(req["baseline_sha256"] == doc["baseline_sha256"],
                      "physical baseline pin differs")
            checks.pair("physical_baseline",req,"baseline","baseline_sha256")
        else:
            bad = True
    except (KeyError, ValueError, TypeError, AttributeError):
        bad = True
    return checks, bad


def summarize(req, doc):
    checks, bad = inspect(req, doc)
    return checks.summary(structure_error=bad)
