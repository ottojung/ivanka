"""Count founder-sanctioned reruns of purged frozen-rival successes.

Founder decision 2026-12-17T18:44:15Z ("Rerun them", see AGENTS.md "Counted
rerun of a purged success"): frozen-rival arms whose published success lost
its whole local evidence root to the 2026-12-14 disk purge ran once more under
an ivanka.p1.sanctioned-rerun-purged-success.v1 authorization. For exactly the
pinned arms below, the rerun (published as a later attempt of the same version
and input) counts in place of the published primary success, whatever its
outcome, so every counted metric of the arm comes from one run.

The kept-root rerun ("Rerun the 12", 19:27:14Z) and the failed-arm rerun
("Rerun them", 20:47:14Z) count the same way. A failed-arm pin names
replaced_outcome "failure"; without it the replaced primary must be a success.

Every pin must match exactly; any drift fails closed instead of guessing.
"""

# (version identity, cohort, canonical alias) -> pins
COUNTED_PURGED_RERUNS = {}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def counted_cases(version, decisions=None):
    """The version's primary cases with every pinned rerun swapped in."""
    decisions = COUNTED_PURGED_RERUNS if decisions is None else decisions
    cases = list(version.get("cases", []))
    identity = version.get("identity")
    for (key_identity, cohort, alias), pins in decisions.items():
        if key_identity != identity:
            continue
        where = [i for i, c in enumerate(cases)
                 if c.get("cohort") == cohort and c.get("canonical_alias") == alias]
        _require(len(where) == 1, f"counted rerun {alias}: published case missing")
        current = cases[where[0]]
        variant = pins["input_sha256"]
        _require(current.get("evidence_sha256") == pins["replaced_evidence_sha256"]
                 and current.get("outcome") == pins.get("replaced_outcome", "success")
                 and current.get("input_sha256") == variant
                 and current.get("input_variant") == variant,
                 f"counted rerun {alias}: published case changed")
        later = [a for a in version.get("other_attempts", [])
                 if a.get("evidence_sha256") == pins["counted_evidence_sha256"]]
        _require(len(later) == 1, f"counted rerun {alias}: rerun missing")
        later = later[0]
        _require(later.get("cohort") == cohort and later.get("canonical_alias") == alias
                 and later.get("outcome") in ("success", "failure")
                 and later.get("outcome") == pins["counted_outcome"]
                 and later.get("input_sha256") == variant
                 and later.get("input_variant") == variant,
                 f"counted rerun {alias}: rerun is not the pinned attempt")
        cases[where[0]] = later
    return cases
