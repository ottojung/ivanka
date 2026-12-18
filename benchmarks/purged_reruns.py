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

The founder's single rerun of candidate 6796a50's H017 ("Rerun both",
2026-12-18T15:58:49Z) counts the same way, with replaced_outcome "failure".

Every pin must match exactly; any drift fails closed instead of guessing.
"""

# (version identity, cohort, canonical alias) -> pins
COUNTED_PURGED_RERUNS = {
    # 2026-12-18T15:58:49Z "Rerun both": 6796a50 H017 (intent 024 replacement input).
    ("5dd0d562e66863b35f5ab3580ee5e44ee265e845f58f743504b37211906e1daa", "synthetic", "H017-513f04851723011c"): {
        "replaced_evidence_sha256": "9e3942f14750da24b721dee05d8f7dc1bec36481e41801a4aa7d70013ffa2f83",
        "replaced_outcome": "failure",
        "counted_evidence_sha256": "fe7359d1d96f7d5966c1195cbf71cd200e11f1fcf6e8f3e52f53b6476173ff9e",
        "counted_outcome": "success",
        "input_sha256": "513f04851723011c69d6c564e026fc07129135081363b7177fe63e6b0a728362",
    },
}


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
