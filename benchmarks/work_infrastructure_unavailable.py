"""Resolve P5 execution obligations of arms with no counted outcome (intent 025 rule 5).

Founder decision 2026-12-29T18:19:12Z ("Only that assembler", message
cmsg_01HXcEhREUNnAc1NnrFquBucN9oc6ySjA6hfXfhDjcvy4s): when an arm's five
grants leave it with no counted outcome, only that assembler is left out on
that sample; the others are still compared there. The same holds for Ivanka
and every rival. `purged_reruns.UNAVAILABLE_ARMS` pins each such arm, its
dropped evidence and every grant; this module regenerates the P5 resolution
records from that table and the signed version, never from a log line.
"""
from benchmarks import purged_reruns

SCHEMA = "ivanka.p5.infrastructure-unavailable-arm.v1"
DECISION = {
    "message": "cmsg_01HXcEhREUNnAc1NnrFquBucN9oc6ySjA6hfXfhDjcvy4s",
    "utc": "2026-12-29T18:19:12Z",
    "words": "Only that assembler",
}
MAX_GRANTS = 5


def require(ok, message):
    if not ok:
        raise ValueError(message)


def records(evidence, report, reference, *, unavailable=None):
    """Resolution records for exactly the report's arms, checked against the pins."""
    unavailable = purged_reruns.UNAVAILABLE_ARMS if unavailable is None else unavailable
    require(isinstance(report, dict) and report.get("schema") == SCHEMA
            and report.get("decision") == DECISION
            and isinstance(report.get("rows"), list) and report["rows"],
            "unexpected infrastructure-unavailable report")
    seen, out = set(), []
    for row in report["rows"]:
        require(isinstance(row, dict) and isinstance(row.get("sample"), str)
                and isinstance(row.get("tool"), str)
                and isinstance(row.get("input_sha256"), str)
                and (row["sample"], row["tool"]) not in seen,
                "invalid infrastructure-unavailable row")
        seen.add((row["sample"], row["tool"]))
        alias = row["sample"] + "-" + row["input_sha256"][:16]
        pins = unavailable.get((row.get("identity"), "synthetic", alias))
        require(pins is not None and pins["input_sha256"] == row["input_sha256"]
                and list(pins["grants"]) == list(row.get("grants", ()))
                and len(set(pins["grants"])) == MAX_GRANTS,
                "infrastructure-unavailable arm is not pinned")
        versions = [v for v in evidence.get("image_versions", [])
                    if v.get("identity") == row["identity"] and v.get("tool") == row["tool"]]
        require(len(versions) == 1, "infrastructure-unavailable version differs")
        version = versions[0]
        require(pins["dropped_evidence_sha256"] in purged_reruns._published_evidence(version),
                "infrastructure-unavailable evidence is not published")
        require(not [c for c in purged_reruns.counted_cases(version, unavailable=unavailable)
                     if c.get("cohort") == "synthetic" and c.get("canonical_alias") == alias],
                "infrastructure-unavailable arm still has a counted case")
        out.append({"kind": "resolution", "sample": row["sample"], "tool": row["tool"],
                    "metric": "execution", "reason": "infrastructure_unavailable",
                    "evidence": reference})
    return out
