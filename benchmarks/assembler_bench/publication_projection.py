"""Validate additive diagnostic projections without cloning unrelated evidence."""


def apply_plans(report, key, plans, validate):
    """Copy only the containers a projection edits; validators are read-only.

    A plan replaces one tool's proof and diagnostic maps. Every other field
    is shared with the original report for validation, not modified. Publish
    the plans to the caller's existing rows only after validation succeeds.
    """
    changed = {}
    for row, tool, proof, diagnostics in plans:
        if id(row) not in changed:
            changed[id(row)] = {**row, key: dict(row.get(key, {})),
                                "diagnostics": dict(row.get("diagnostics", {}))}
        target = changed[id(row)]
        target[key][tool] = proof
        target["diagnostics"][tool] = diagnostics
    candidate = {**report, "runs": [
        {**run, "samples": [changed.get(id(row), row) for row in run["samples"]]}
        for run in report["runs"]]}
    validate(candidate)
    for row, tool, proof, diagnostics in plans:
        row.setdefault(key, {})[tool] = proof
        row.setdefault("diagnostics", {})[tool] = diagnostics
    return len(plans)
