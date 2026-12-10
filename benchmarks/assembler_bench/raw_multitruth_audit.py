"""Describe original-input raw multi-truth evidence in one signed frame.

The original receipt projection is deliberately distinct from the hybrid
raw view. This diagnostic never fills a missing raw measurement with a
final MAX value, mixes image versions, or evaluates qualification.
"""
import argparse
import json
from itertools import combinations
from pathlib import Path
import tempfile

from benchmarks import raw_multitruth_alignment as raw
from benchmarks.weighted_alignment import ROSTER
from . import branch_data, mixture_canonical as canonical, raw_publication as publication
from . import likelihood_comparison as lc
from . import version_publication as version_registry
from .version_publication import digest, encode

SCHEMA = "ivanka.raw-multitruth-family-audit.v1"
STATES = ("execution_failure", "raw_unavailable", "not_observed", "native_fasta",
          "historical_csv_native_prefix", "historical_csv_count_matched",
          "historical_csv_proxy")


def provenance(proof):
    """Use the least-specific provenance if multiple CSV copies survive."""
    kinds = {x["provenance"] for x in proof["raw_sources"].values()}
    native = {"pinned", "retained_sibling_snapshot"}
    if kinds <= native and kinds:
        return "native_fasta"
    csv = STATES[4:]
    publication.require(bool(kinds) and kinds <= set(csv), "mixed raw provenance")
    return next(kind for kind in reversed(csv) if kind in kinds)


def arm(row, tool, registry, view):
    """Check the published raw axes against the bound base proof."""
    pair = view["values"].get(tool)
    if tool in row.get("failures", []):
        publication.require(pair is None, "failed arm has canonical raw value")
        return {"state": "execution_failure"}
    proof = canonical.base_measurement(row, tool, registry)
    if proof is None:
        publication.require(pair is None, "unbound canonical raw value")
        return {"state": "raw_unavailable"}
    return scored_arm(row, proof, pair, proof["image_sha256"],
                      row.get("diagnostics", {}).get(tool, {}).get(canonical.COVERED),
                      row.get("score", {}).get(tool))


def scored_arm(row, proof, pair, image, covered, uncovered):
    refs = row.get("truth_reference", {})
    publication.require(proof["revision"] == raw.REVISION
                        and set(proof["per_truth"]) == set(refs)
                        and all(p["length"] == refs[name]["length"]
                                for name, p in proof["per_truth"].items()),
                        "raw proof truth roster differs")
    publication.require(all(isinstance(refs[name].get("sequence_sha256"), str)
                            and refs[name]["sequence_sha256"] == p["truth_sha256"]
                            for name, p in proof["per_truth"].items()),
                        "raw proof truth digest differs or is missing")
    publication.require(pair == [proof["score"], proof["score"]],
                        "canonical raw axes differ")
    fractions = [p["fraction"] for p in proof["per_truth"].values()]
    identity = (proof["input_sha256"], proof["truth_sha256"],
                tuple(sorted((name, p["truth_sha256"], p["length"])
                             for name, p in proof["per_truth"].items())))
    return {"state": provenance(proof), "score": proof["score"],
            "weak_truth": min(fractions), "strong_truth": max(fractions),
            "unmatched": sum(p["contig_sha256"] is None
                             for p in proof["per_truth"].values()),
            "input_identity": identity, "image": image,
            "covered": covered, "uncovered": uncovered}


def measured(a):
    return a["state"] not in STATES[:3]


def tool_summary(arms):
    present = [a for a in arms if measured(a)]
    return {"states": {s: sum(a["state"] == s for a in arms) for s in STATES},
            "measured": len(present),
            "images": len({a["image"] for a in present}),
            "raw_score": lc.stats([a["score"] for a in present]),
            "weaker_truth_fraction": lc.stats([a["weak_truth"] for a in present]),
            "stronger_truth_fraction": lc.stats([a["strong_truth"] for a in present]),
            "unmatched_truths": {str(n): sum(a["unmatched"] == n for a in present)
                                 for n in range(3)},
            "raw_minus_historical_final": {
                stage: lc.stats([a["score"] - a[stage] for a in present
                                 if lc.number(a.get(stage))])
                for stage in ("covered", "uncovered")}}


def compare(rows, rival):
    values = []
    missing = incompatible = 0
    for arms in rows:
        a, b = arms["ivanka"], arms[rival]
        if not measured(a) or not measured(b):
            missing += 1
        elif a["input_identity"] != b["input_identity"]:
            incompatible += 1
        else:
            values.append(a["score"] - b["score"])
    return {"eligible_cases": len(rows), "missing_pairs": missing,
            "incompatible_pairs": incompatible, "compatible_pairs": len(values),
            "wins": sum(lc.sign(v) == 1 for v in values),
            "ties": sum(lc.sign(v) == 0 for v in values),
            "losses": sum(lc.sign(v) == -1 for v in values),
            "difference": lc.stats(values)}


def panel(rows, tools):
    return {"cases": len(rows),
            "tools": {t: tool_summary([r[t] for r in rows]) for t in tools},
            "ivanka_vs_original_rivals": {t: compare(rows, t)
                                         for t in ROSTER if t != "ivanka"}}


def version_arm(row, case, version, registry, view, base):
    """Bind a version observation to the original input, never a variant."""
    key = "ivanka--" + version["identity"]
    pair = view["values"].get(key)
    if case is None:
        publication.require(pair is None, "unbound version raw value")
        return {"state": "not_observed"}
    publication.require(not case.get("input_variant") and case["cohort"] == "synthetic"
                        and case["canonical_alias"] == row["alias"]
                        and case.get("family") == row["family"],
                        "version is not an original family case")
    if case["outcome"] != "success":
        publication.require(pair is None, "failed version has raw value")
        return {"state": "execution_failure"}
    proof = registry["versions"].get(case["evidence_sha256"])
    if proof is None:
        publication.require(pair is None, "unbound version raw value")
        return {"state": "raw_unavailable"}
    publication.require(proof["identity"] == version["identity"]
                        and proof["tool"] == "ivanka"
                        and proof["alias"] == case["canonical_alias"]
                        and proof["input_sha256"] == case["input_sha256"],
                        "version raw binding differs")
    result = scored_arm(row, proof, pair, version["identity"],
                        case.get("covered_score"), case.get("uncovered_score"))
    # A base proof is the independent reference for the original input.
    # If it is absent, do not infer identity from an alias or family label.
    if not measured(base) or result["input_identity"] != base["input_identity"]:
        return {"state": "raw_unavailable", "original_input_unverified": True}
    if version.get("source_commit"):
        result["source_commit"] = version_registry.measurement_source(version, case)
    return result


def compare_versions(a, b, source_rows):
    """One intersection, with direction a minus b; no ranking or pooling."""
    def summarize_group(aliases):
        rows = [{"ivanka": a[x], "other": b[x]} for x in aliases]
        comparison = compare(rows, "other")
        matched = [(a[x], b[x]) for x in aliases
                   if measured(a[x]) and measured(b[x])
                   and a[x]["input_identity"] == b[x]["input_identity"]]
        return {**comparison,
                "both_assigned_a": sum(x["unmatched"] == 0 for x, y in matched),
                "both_assigned_b": sum(y["unmatched"] == 0 for x, y in matched),
                "weaker_truth_difference": lc.stats(
                    [x["weak_truth"] - y["weak_truth"] for x, y in matched])}
    return {"all": summarize_group(list(source_rows)),
            "families": {f: summarize_group([x for x, r in source_rows.items()
                                             if r["family"] == f])
                         for f in sorted(raw.FAMILIES)}}


def observe_versions(evidence, registry, source_rows, view, base_by_alias):
    """Share exact original-input observations with case-level diagnostics."""
    selected = [v for v in evidence.get("image_versions", []) if v["tool"] == "ivanka"]
    identities = [v["identity"] for v in selected]
    publication.require(len(identities) == len(set(identities)), "duplicate version identity")
    for v in selected:
        identity = v["identity"]
        key = "ivanka--" + identity
        # The canonical catalog may coalesce a legacy image. Do not silently
        # associate that coalesced receipt with a new version identity.
        if key not in view["tools"]:
            continue
        cases = {}
        excluded = 0
        for c in v["cases"]:
            if c["cohort"] != "synthetic" or c.get("family") not in raw.FAMILIES:
                continue
            if c.get("input_variant") or c["canonical_alias"] not in source_rows:
                excluded += 1
                continue
            alias = c["canonical_alias"]
            publication.require(alias not in cases, "duplicate original version case")
            cases[alias] = c
        if not cases and not excluded:
            publication.require(all(view["rows"][alias]["values"].get(key) is None
                                    for alias in source_rows), "unbound version raw value")
            continue
        unverified = 0
        observed = {}
        for alias, row in source_rows.items():
            base = base_by_alias[alias]
            a = version_arm(row, cases.get(alias), v, registry, view["rows"][alias],
                            base["ivanka"])
            observed[alias] = a
            unverified += bool(a.get("original_input_unverified"))
        yield v, observed, excluded, unverified


def versions(evidence, registry, source_rows, view, base_by_alias):
    result, observations = {}, {}
    for v, observed, excluded, unverified in observe_versions(
            evidence, registry, source_rows, view, base_by_alias):
        groups = {f: [] for f in sorted(raw.FAMILIES)}
        for alias, row in source_rows.items():
            base = base_by_alias[alias]
            groups[row["family"]].append({**base, "ivanka": observed[alias],
                                         "historical_base": base["ivanka"]})
        def summarize_group(rows):
            return {"cases": len(rows), "ivanka": tool_summary([r["ivanka"] for r in rows]),
                    "vs_historical_base": compare(rows, "historical_base"),
                    "vs_original_rivals": {t: compare(rows, t) for t in ROSTER if t != "ivanka"}}
        observations[v["identity"]] = observed
        result[v["identity"]] = {
            "kind": v["kind"], "source_commit": v.get("source_commit"),
            "measured_source_commits": sorted({a["source_commit"] for a in observed.values()
                                               if measured(a) and a.get("source_commit")}),
            "preferred": v.get("preferred") is True,
            "excluded_variant_or_nonoriginal_cases": excluded,
            "original_input_unverified": unverified,
            "all": summarize_group([r for rows in groups.values() for r in rows]),
            "families": {f: summarize_group(rows) for f, rows in groups.items()}}
    pairs = []
    for a, b in combinations(sorted(observations), 2):
        # Omit empty intersections, but retain every comparison with
        # at least one measured same-input pair and its full denominator.
        pair = compare_versions(observations[a], observations[b], source_rows)
        if pair["all"]["compatible_pairs"]:
            pairs.append({"a": a, "b": b, **pair})
    return result, pairs


def original_context(report, evidence):
    """Validate one original cohort and its bound raw evidence."""
    registry = evidence["raw_alignment"]
    publication.validate(registry)
    candidates = [r for r in report["runs"] if r["cohort"] == "synthetic"
                  and not r.get("archive") and r.get("expected_sample_count") == 464]
    publication.require(len(candidates) == 1, "canonical synthetic run unavailable")
    run = candidates[0]
    view = registry["canonical"]
    publication.require(view["revision"] == publication.REVISION
                        and view["schema"] == canonical.SCHEMA, "wrong raw canonical view")
    view = view["views"][run["id"]]
    publication.require(view["source_sha256"] == digest(encode(run)),
                        "raw canonical view source differs")
    publication.require(len(run["samples"]) == 464
                        and len({r["alias"] for r in run["samples"]}) == 464,
                        "canonical sample roster differs")
    tools = tuple(t for t in run["tools"] if t != "micall-remap")
    publication.require(len(set(tools)) == len(tools) and set(ROSTER) <= set(tools),
                        "canonical tool roster differs")
    families = {f: [] for f in sorted(raw.FAMILIES)}
    source_rows, base_by_alias = {}, {}
    for row in run["samples"]:
        family = row.get("family")
        if family not in families:
            continue
        v = view["rows"][row["alias"]]
        publication.require(v["family"] == family, "canonical family differs")
        arms = {t: arm(row, t, registry, v) for t in tools}
        families[family].append(arms)
        source_rows[row["alias"]] = row
        base_by_alias[row["alias"]] = arms
    publication.require(all(len(rows) == 16 for rows in families.values()),
                        "multi-truth family roster differs")
    version_registry.validate(evidence.get("image_versions", []))
    return registry, view, tools, families, source_rows, base_by_alias


def summarize(report, evidence):
    registry, view, tools, families, source_rows, base_by_alias = original_context(report, evidence)
    version_summaries, pairs = versions(evidence, registry, source_rows, view, base_by_alias)
    return {"schema": SCHEMA, "qualification_claim": False,
            "scope": "original 112 synthetic two-scoring-truth base receipt arms and separately bound versions; excludes remap and input variants",
            "limitations": "base images may differ from the current champion; final MAX is a different objective; missing evidence is not zero; paired comparisons require identical input and truth bindings",
            "raw_registry_entries": {"base": len(registry["base"]),
                                     "versions": len(registry["versions"])},
            "all": panel([r for group in families.values() for r in group], tools),
            "families": {f: panel(rows, tools) for f, rows in families.items()},
            "ivanka_versions": version_summaries, "ivanka_version_pairs": pairs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-repository", type=Path)
    parser.add_argument("--snapshot")
    args = parser.parse_args()
    publication.require((args.snapshot_repository is None) == (args.snapshot is None),
                        "both local signed repository and exact snapshot required")
    if args.snapshot_repository is None:
        with tempfile.TemporaryDirectory(prefix="raw-multitruth-audit-") as directory:
            branch = branch_data.Branch(directory)
            tip = branch.tip()
            publication.require(tip is not None, "signed benchmark-data unavailable")
            frame = branch.read(tip)
    else:
        tip = args.snapshot
        frame = branch_data.read_local_commit(args.snapshot_repository, tip)
    assets = branch_data.unpack(frame)
    result = summarize(json.loads(assets["runs.json"]),
                       json.loads(assets["assembler-evidence.json"]))
    print(json.dumps({"snapshot_commit": tip, **result}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
