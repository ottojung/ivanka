"""Count frozen-rival failures at the 4 GB memory cap on replacement inputs.

Founder decision 2026-12-18T19:10:41Z ("Count caps, rerun rest", message
cmsg_01HXcEhREUNnAc1NnrFquBucPYNdd4fc1CL77veYPzHctX): a frozen-rival arm on an
adopted intent 024 replacement input whose counted outcome is a failure at the
4 GB memory cap is a genuine failure of that assembler, as a physical row's
resource-contract failure is. Other failed arms are not resolved here.

Each row is bound to the signed publication, never inferred from a log line:
the counted case (pinned reruns swapped in) of the named rival version must be
the published failure; its local arm root, replayed through the same reader
the publisher uses, must reproduce exactly that evidence digest; and the
replayed arm must show the cap itself, either the kernel's cgroup out-of-memory
kill at the 4,000,000,000-byte limit or the shared guard's observed-RSS trip
above it. A missing score is never replaced by a number.
"""
import json
from pathlib import Path

from benchmarks import purged_reruns

SCHEMA = "ivanka.p5.replacement-rival-memory-cap-failure.v1"
DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucPYNdd4fc1CL77veYPzHctX",
    "utc": "2026-12-18T19:10:41Z",
    "words": "Count caps, rerun rest",
}
CAP_BYTES = 4_000_000_000
MEMORY_FLAG = "--memory=%d" % CAP_BYTES
# cgroup v2 memory.peak stops a few pages short of memory.max.
KERNEL_PEAK_SLACK_BYTES = 1_048_576
CLASSES = ("kernel_oom_at_cap", "guard_observed_rss_above_cap")
RIVALS = ("abyss", "haploflow", "iva", "megahit", "spades", "velvet")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def replay(root):
    """(digest, arm) for every terminal observation of one arm root, as published."""
    from benchmarks.assembler_bench import version_publication as vp
    from benchmarks.expanded import calibration_readback as rb
    from benchmarks.expanded.p1_full464_controller import DEFAULT_DATA
    root = Path(root)
    spec = json.loads((root / "version-source.json").read_bytes())
    campaign_path = Path(spec["campaign_path"])
    campaign = vp.pinned(campaign_path, spec["campaign_sha256"])
    source, image = campaign["candidate_source_commit"], campaign["candidate_image"]
    plan_path = Path(spec["plan_path"])
    report = rb.collect(campaign_path.parent, campaign_sha=spec["campaign_sha256"],
                        plan_path=plan_path, plan_sha=spec["plan_sha256"],
                        parent_root=Path(DEFAULT_DATA), tool=campaign["calibration_rival"],
                        source=source, image=image, receipt_sha=campaign["receipt_sha256"])
    out = []
    for record in report["records"]:
        plan = rb.execution.load_plan(plan_path, spec["plan_sha256"], Path(DEFAULT_DATA),
                                      [record["case"]])
        entry = plan["cases"][record["case"]]
        folder = Path(record["evidence_root"])
        row = vp.pinned(folder / "case.json", record["case_sha256"])
        vp.pinned(folder / "terminal_evidence.json", record["terminal_sha256"])
        arm = rb.historical.verify_row(folder.parent, row, source, image,
                                       Path(plan["candidate_root"]), entry["candidate_sha256"])
        out.append((vp.digest(vp.encode(arm)), arm))
    return out


def _events(text):
    pairs = (line.split() for line in (text or "").splitlines())
    return {p[0]: int(p[1]) for p in pairs if len(p) == 2 and p[1].isdigit()}


def cap_class(arm):
    """The cap that ended a failed arm, or None when it is not a cap failure."""
    if arm.get("status") != "failed" or MEMORY_FLAG not in (arm.get("argv") or []):
        return None
    cgroup = (arm.get("kernel_accounting") or {}).get("cgroup") or {}
    peak = cgroup.get("memory.peak")
    # The guard records cgroup files verbatim, as text.
    peak = int(peak) if isinstance(peak, str) and peak.strip().isdigit() else None
    if (_events(cgroup.get("memory.events")).get("oom_kill", 0) >= 1
            and peak is not None and peak >= CAP_BYTES - KERNEL_PEAK_SLACK_BYTES):
        return "kernel_oom_at_cap"
    guard = arm.get("guard_result") or {}
    rss = guard.get("peak_rss")
    if (arm.get("guard_error") == "observed_rss_limit"
            and guard.get("rss_sample_scope") == "whole_container_process_tree"
            and type(rss) is int and rss >= CAP_BYTES):
        return "guard_observed_rss_above_cap"
    return None


def _counted_failure(evidence, row):
    versions = [v for v in evidence.get("image_versions", [])
                if v.get("identity") == row["identity"] and v.get("tool") == row["tool"]]
    require(len(versions) == 1, "cap failure version differs")
    alias = row["sample"] + "-" + row["input_sha256"][:16]
    cases = [c for c in purged_reruns.counted_cases(versions[0])
             if c.get("cohort") == "synthetic" and c.get("canonical_alias") == alias]
    require(len(cases) == 1 and cases[0].get("outcome") == "failure"
            and cases[0].get("input_sha256") == row["input_sha256"]
            and cases[0].get("input_variant") == row["input_sha256"]
            and cases[0].get("evidence_sha256") == row["evidence_sha256"],
            "cap failure is not the counted published failure")


def records(evidence, report, reference, *, replayer=replay):
    """Resolution records for exactly the report's cap failures, regenerated from evidence."""
    require(isinstance(report, dict) and report.get("schema") == SCHEMA
            and report.get("decision") == DECISION
            and report.get("cap_bytes") == CAP_BYTES
            and isinstance(report.get("rows"), list) and report["rows"],
            "unexpected replacement cap failure report")
    seen, out = set(), []
    for row in report["rows"]:
        require(isinstance(row, dict) and row.get("tool") in RIVALS
                and isinstance(row.get("sample"), str)
                and (row["sample"], row["tool"]) not in seen
                and row.get("class") in CLASSES
                and Path(str(row.get("arm_root"))).is_absolute(),
                "invalid replacement cap failure row")
        seen.add((row["sample"], row["tool"]))
        _counted_failure(evidence, row)
        arms = [arm for digest, arm in replayer(row["arm_root"])
                if digest == row["evidence_sha256"]]
        require(len(arms) == 1, "cap failure arm does not replay to its published evidence")
        require(cap_class(arms[0]) == row["class"], "cap failure class differs")
        out.append({"kind": "resolution", "sample": row["sample"], "tool": row["tool"],
                    "metric": "execution", "reason": "irreducible_assembler_failure",
                    "evidence": reference})
    return out
