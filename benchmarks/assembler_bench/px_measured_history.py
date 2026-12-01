"""Build a historical case snapshot from the original indexed observations.

This is posthoc verification only: no workload launch, new score or receipt
rewrite. The archive's original inputs and results remain authoritative.
"""
from . import px_cohort_scheduler as sched
from . import px_cohort_ingest as ingest


def cases(root, tool, old, adapter, identifiers, real_data):
    """Reconstruct every publishable historical observation from pinned data."""
    bindings = ingest._PhysicalBindings(real_data)
    synthetic = ingest._SyntheticBindings()
    provenance = dict(old, adapter_commit=adapter)
    result = []
    for name in sorted(identifiers):
        arm = sched.arm_from_receipt(root, name)
        receipt = sched.verify_receipt(root, arm)
        if (arm["tool_id"] != tool or arm["image_sha256"] != old["image_sha256"]
                or arm["adapter_commit"] != adapter
                or arm["source_commit"] != old["source_commit"]):
            raise ValueError("historical observation has wrong version")
        case = ingest._case(root, name, receipt, provenance, real_data,
                            bindings, synthetic)
        if case is None:
            raise ValueError("old observation lacks complete publishable evidence: " + name)
        result.append(case)
    bindings.verify_unchanged()
    synthetic.verify_unchanged()
    return result


def check_snapshot(root, plan):
    """Verify the exact historical public case snapshot before reading it."""
    path = root / "measured-cases.json"
    if sched.sha256_file(path) != plan.get("measured_cases_sha256"):
        raise ValueError("measured case snapshot changed")
    from .px_version_archive import _read
    rows = _read(path)
    if not isinstance(rows, list):
        raise ValueError("invalid measured case snapshot")
    return rows
