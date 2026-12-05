"""Pin and revalidate explicit terminal PX cleanup targets, never new paths."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from benchmarks.retention_policy import POLICY


def targets(root, manifest, digest):
    """Accept only a complete unchanged dry-run log for the exact PX root."""
    root, manifest = Path(root), Path(manifest)
    if (root.resolve() != root or manifest.resolve() != manifest
            or not manifest.is_file()):
        raise ValueError("noncanonical reviewed cleanup plan")
    data = manifest.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("reviewed plan digest differs")
    rows = [json.loads(line) for line in data.splitlines()]
    if not rows or rows[-1].get("root") != str(root) or rows[-1].get("policy") != POLICY:
        raise ValueError("reviewed plan root or policy differs")
    totals = Counter()
    seen, selected = set(), []
    for row in rows[:-1]:
        status = row.get("status")
        if status not in ("planned", "refused", "conformant_unverified"):
            raise ValueError("reviewed plan is not a dry run")
        path = Path(row["path"])
        if (not path.is_absolute() or path in seen or not path.is_relative_to(root)
                or path.resolve() != path):
            raise ValueError("duplicate or out-of-scope reviewed path")
        seen.add(path)
        size, count = row.get("planned_bytes", 0), row.get("planned_files", 0)
        if type(size) is not int or type(count) is not int or size < 0 or count < 0:
            raise ValueError("invalid reviewed size or file count")
        totals[status] += 1
        totals["planned_bytes"] += size
        if status == "planned":
            if row.get("policy") != POLICY:
                raise ValueError("reviewed arm policy differs")
            if size:
                if path.parent not in (root/"outputs", root/"remap/attempts"):
                    raise ValueError("out-of-scope reviewed terminal arm")
                if not count:
                    raise ValueError("nonempty reviewed target without files")
                selected.append(row)
        elif size:
            raise ValueError("nonplanned row claims disposable bytes")
    totals["removed_unlisted_allocated_bytes"] = 0
    if dict(totals) != rows[-1].get("summary"):
        raise ValueError("reviewed plan incomplete or totals differ")
    return sorted(selected, key=lambda x: (-x["planned_bytes"], x["path"]))


def check_arm(current, reviewed):
    """Called while the arm's actual writer barrier is held."""
    if reviewed is not None and any(current.get(k) != reviewed.get(k) for k in
                                    ("path", "policy", "planned_bytes", "planned_files")):
        raise ValueError("reviewed target changed; new dry run required")


def execute(root, manifest, digest, store, clean_one, *, apply=False):
    """Re-run the existing ownership/evidence proof on every reviewed target."""
    if Path(root) != store.root:
        raise ValueError("reviewed plan must target the exact shared PX root")
    for row in targets(root, manifest, digest):
        folder = Path(row["path"])
        try:
            yield clean_one(folder, store, apply, reviewed=row)
        except Exception as exc:
            yield {"path": str(folder), "status": "refused", "reason": str(exc)}
