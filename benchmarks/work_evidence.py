"""Read-only live graph inputs from the signed benchmark-data snapshot.

The public snapshot supplies the canonical manifest and compatible metrics.
Private checks use ordinary shared evidence records. Preserve scientific
provenance without an internal signing or trust infrastructure.
"""
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from benchmarks import purged_reruns
from benchmarks.assembler_bench import branch_data
from benchmarks.evidence_resolution import RESOLUTION_REASONS, obligations
from benchmarks.performance_tag import TaggedVersion
from benchmarks.qualification_dsl import (All, EvidenceSummary, METRIC_KEYS, Panel, Physical, Q,
                                           ROSTER, Synthetic, exact_fraction_text, rational)

SCHEMA = "ivanka.work-evidence.v2"
COHORT = "synthetic-cohort.json"
COHORT_SCHEMA = "ivanka.synthetic-cohort.v1"
SELECTION_SCHEMA = "ivanka.p1.admission-selection.v1"
DEFAULT_ROOT = Path("/workspace/ivanka-work-evidence")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA64 = re.compile(r"[0-9a-f]{64}\Z")
REMOTE = branch_data.REMOTE
PX_TOOLS = ("skesa", "idba-ud", "minia", "ray", "unicycler", "tadpole",
            "soapdenovo2", "fermi-lite", "penguin", "savage-denovo", "micall-remap")

# These public values have an explicit uncovered-stage identity. Exact coverage,
# clipping and hardware-specific instruction comparability require additional
# stage/counter provenance; never map a generic metric just by its name.
PUBLIC_DIAGNOSTICS = {
    "likelihood": "uncovered_exact_mean_pair_nll",
    "continuity": "uncovered_longest_supported_segment_nt",
    "kmer_precision": "uncovered_molecule_kmer_precision",
    "kmer_recall": "uncovered_molecule_kmer_recall",
    "unmapped_to_covered_fraction": "unmapped_to_covered_fraction",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_json(raw):
    return json.loads(raw, parse_float=Decimal)


def manifest(report):
    runs = {}
    for run in report["runs"]:
        if run.get("archive") or run.get("cohort") not in ("real", "synthetic"):
            continue
        cohort = run["cohort"]
        require(cohort not in runs, "ambiguous canonical cohort")
        prefix, count = ("R", 198) if cohort == "real" else ("H", 464)
        aliases = [row["alias"] for row in run["samples"]]
        require(len(aliases) == count and
                set(aliases) == {f"{prefix}{i:03d}" for i in range(1, count + 1)}
                and run.get("expected_sample_count") == count
                and SHA64.fullmatch(run.get("source_manifest_sha256", "")),
                "canonical cohort manifest unavailable or changed")
        require(set(ROSTER) <= set(run["tools"]), "private roster absent")
        runs[cohort] = run
    require(set(runs) == {"real", "synthetic"}, "canonical cohorts missing")
    return runs


def published_px_progress(report):
    """A conservative terminal-outcome readback of signed public PX results."""
    runs = manifest(report)
    terminal = 0
    expected = 0
    for run in runs.values():
        for row in run["samples"]:
            for tool in PX_TOOLS:
                expected += 1
                if tool in run["tools"] and (tool in row.get("failures", [])
                        or row.get("score", {}).get(tool) is not None):
                    terminal += 1
    return {"terminal": terminal, "expected": expected,
            "complete": terminal == expected}


def integrated_versions(evidence):
    return [v for v in evidence.get("image_versions", [])
            if v.get("tool") == "ivanka" and v.get("kind") == "image"
            and v.get("identity") == v.get("container_image_id")
            and SHA64.fullmatch(v.get("identity", ""))
            and SHA40.fullmatch(v.get("source_commit", ""))]


def profile(version, panel):
    """Scope-specific evidence and qualifications, never a cross-image splice."""
    from benchmarks.qualifications import CATALOGUE, QA_PHYSICAL, QA_SYNTHETIC
    from benchmarks.workplan import CandidateRuns, CandidateMetrics, Context, DiagnosticPanel
    context = Context(panel)
    scopes = {}
    for scope, metric, predicate in (
            (Physical, "covered_alignment", QA_PHYSICAL),
            (Synthetic, "hybrid_alignment", QA_SYNTHETIC)):
        rows = panel.select(scope)
        runs = CandidateRuns(scope)(context)
        values = CandidateMetrics(scope, metric)(context)
        dominance = Q(predicate).evaluate(panel)
        evidence = EvidenceSummary(dominance)
        scopes[scope.value] = {
            "expected": len(rows),
            "attempted": sum(r.arms.get("ivanka", {}).get("status") in ("success", "failed")
                             for r in rows),
            "successful": sum(r.success("ivanka") for r in rows),
            "missing_attempts": len(runs["missing_attempts"]),
            "candidate_failures": len(runs["candidate_failures"]),
            "missing_alignment_observations": len(values["missing_candidate_metrics"]),
            "alignment_measured": sum(r.value(metric, "ivanka") is not None for r in rows),
            "candidate_obligations_satisfied": runs["done"] and values["done"],
            "alignment_empirical_pass": evidence["empirical_pass"],
            "alignment_dominance": {"status": dominance["status"], **evidence},
        }
    evaluations = {name: CATALOGUE[name].evaluate(panel)
                   for name in ("QA0", "QR0", "QR+", "QT0", "QT+", "QMET+")}
    reports = {name: EvidenceSummary(report) for name, report in evaluations.items()}
    floor = evaluations["QA0"]
    scopes["synthetic"]["alignment_floor"] = {
        "status": floor["status"], **reports["QA0"],
        "violations": [v for check in floor["checks"] for v in check["violations"]],
    }
    obligations_satisfied = {
        "QA0": scopes["synthetic"]["candidate_obligations_satisfied"],
        "QR0": CandidateMetrics(All, "peak_ram", full_rival_row=True)(context)["done"],
        "QT0": CandidateMetrics(All, "retired_instructions", full_rival_row=True)(context)["done"],
        "QMET+": DiagnosticPanel(context)["done"],
    }
    obligations_satisfied["QR+"] = obligations_satisfied["QR0"]
    obligations_satisfied["QT+"] = obligations_satisfied["QT0"]
    p, y = scopes["physical"], scopes["synthetic"]
    p0 = p["candidate_obligations_satisfied"] and p["alignment_empirical_pass"]
    p1 = (y["candidate_obligations_satisfied"] and y["alignment_empirical_pass"]
          and reports["QA0"]["empirical_pass"])
    complete = all(s["candidate_obligations_satisfied"] for s in scopes.values())
    return {"identity": version["identity"], "source": version["source_commit"],
            "display_preferred": version.get("preferred", False), "scopes": scopes,
            "joint_alignment_obligations_satisfied": complete,
            "additional_first_attempts": sum(s["missing_attempts"] for s in scopes.values()),
            "failed_comparable_attempts": sum(s["candidate_failures"] for s in scopes.values()),
            "physical_qualified": p0, "synthetic_qualified": p1,
            "observed_empirical_passes": [name for name, report in reports.items()
                                        if report["empirical_pass"]],
            "empirical_qualifications": [name for name, report in reports.items()
                                         if complete and report["empirical_pass"]
                                         and obligations_satisfied[name]],
            "source_epoch": version.get("source_epoch", 0)}


def matched_candidate_comparison(left, right):
    """Descriptive differences on shared measured inputs; not promotion proof."""
    from fractions import Fraction
    previous = {r.id: r for r in right.rows}
    axes = {}
    for label, key, scope, direction in (
            ("physical_alignment", "covered_alignment", Physical, 1),
            ("synthetic_alignment", "hybrid_alignment", Synthetic, 1),
            ("ram", "peak_ram", None, -1),
            ("instructions", "retired_instructions", None, -1)):
        differences = []
        for r in left.rows:
            if scope is not None and r.scope is not scope:
                continue
            old = previous.get(r.id)
            if old is None or old.scope is not r.scope:
                continue
            a, b = r.value(key, "ivanka"), old.value(key, "ivanka")
            if a is None or b is None:
                continue
            delta = direction * (a - b)
            if scope is Physical:
                if r.weight is None or old.weight != r.weight:
                    continue
                rivals = [r.value(key, tool) for tool in ROSTER if tool != "ivanka"]
                delta = r.weight * delta / max(100, a, b, *(v for v in rivals if v is not None))
            differences.append(delta)
        axes[label] = {"pairs": len(differences),
                       "mean_advantage_exact": (exact_fraction_text(sum(differences, Fraction()) / len(differences))
                                                if differences else None),
                       "wins": sum(x > 0 for x in differences),
                       "losses": sum(x < 0 for x in differences)}
    return axes


def synthetic_floor_triage(entries, selected, panel):
    """Explain measured QA0 deficits using compatible alternate observations.

    All entries must be projected from one signed frame and the same adopted
    cohort (as in qualification_selection). Do not pool candidates, replace a
    measurement, choose a target, or change the actual QA0 threshold.
    """
    from collections import Counter
    from benchmarks.qualification_dsl import RIVALS, exact_fraction_from_text

    metric = "hybrid_alignment"
    selected_rows = {r.id: r for r in panel.select(Synthetic)}
    alternatives = [(v, {r.id: r for r in p.select(Synthetic)})
                    for v, p in entries if v["identity"] != selected["identity"]]
    violations = selected["scopes"]["synthetic"]["alignment_floor"]["violations"]

    def rival_signature(row):
        return tuple((tool, row.arms.get(tool, {}).get("status", "missing"),
                      row.value(metric, tool)) for tool in RIVALS)

    result = []
    for violation in violations:
        name = violation["sample"]
        row = selected_rows[name]
        actual = row.value(metric, "ivanka")
        required = exact_fraction_from_text(violation["required"])
        require(actual == exact_fraction_from_text(violation["actual"])
                and actual < required, "QA0 deficit does not bind selected row")
        signature = rival_signature(row)
        measurements, unavailable = [], Counter()
        for version, rows in alternatives:
            other = rows.get(name)
            if other is None or rival_signature(other) != signature:
                unavailable["incompatible_rivals"] += 1
                continue
            status = other.arms.get("ivanka", {}).get("status", "missing")
            score = other.value(metric, "ivanka")
            if score is None:
                reason = {"missing": "missing_attempt", "failed": "failed_attempt",
                          "success": "missing_alignment"}[status]
                unavailable[reason] += 1
                continue
            measurements.append({
                "identity": version["identity"], "source": version["source_commit"],
                "score": exact_fraction_text(score),
                "delta": exact_fraction_text(score - actual),
                "meets_selected_floor": score >= required,
            })
        measurements.sort(key=lambda m: (not m["meets_selected_floor"],
                                         -exact_fraction_from_text(m["score"]),
                                         m["identity"]))
        result.append({
            **violation, "shortfall": exact_fraction_text(required - actual),
            "rival_scores": {tool: exact_fraction_text(value)
                             for tool, _, value in signature if value is not None},
            "alternate_measurements": measurements,
            "alternate_unavailable": dict(sorted(unavailable.items())),
            "alternate_count": len(alternatives),
            "alternate_meets_floor_count": sum(m["meets_selected_floor"]
                                               for m in measurements),
        })
    result.sort(key=lambda r: (-exact_fraction_from_text(r["shortfall"]), r["sample"]))
    return {
        "kind": "measured_qa0_deficits_only",
        "selected_identity": selected["identity"],
        "qualification_claim": False,
        "cases_with_alternate_meeting_floor": sum(
            r["alternate_meets_floor_count"] > 0 for r in result),
        "cases": result,
    }


def _bridge_samples(rows, metric, limit=12):
    """Deterministic quantile panel based on rival difficulty, not pilot wins.

    This is development evidence, not independent validation or qualification.
    """
    from fractions import Fraction
    def key(row):
        scores = [row.value(metric, a) for a in ROSTER if a != "ivanka"]
        best = max((v for v in scores if v is not None), default=Fraction(-1))
        return (best, row.weight if row.weight is not None else Fraction(-1), row.id)
    ranked = sorted(rows, key=key)
    n = min(limit, len(ranked))
    return [ranked[((2 * i + 1) * len(ranked)) // (2 * n)].id for i in range(n)]


def bridge_plan(entries, profiles, selected):
    """Bounded cross-cohort experiments before choosing a full campaign.

    Use at most two broadly measured synthetic challengers and a measured
    physical anchor. Existing observations are never rerun for this plan.
    """
    if selected["joint_alignment_obligations_satisfied"]:
        return {"needed": False, "experiments": [], "new_attempts": 0}
    panels = {v["identity"]: p for v, p in entries}
    physical = [r for r in profiles if r["scopes"]["physical"]["alignment_measured"]]
    synthetic = [r for r in profiles if r["scopes"]["synthetic"]["alignment_measured"]]
    if not physical or not synthetic:
        return {"needed": True, "experiments": [], "new_attempts": 0,
                "reason": "no cross-cohort evidence anchor; design a bounded matched pilot"}
    anchor = max(physical, key=lambda r: (
        r["physical_qualified"], r["scopes"]["physical"]["alignment_measured"],
        r["identity"] == selected["identity"], r["identity"]))
    challengers = sorted((r for r in synthetic if r["identity"] != anchor["identity"]),
                         key=lambda r: (-r["scopes"]["synthetic"]["alignment_measured"], r["identity"]))[:2]
    if not challengers:
        return {"needed": True, "experiments": [], "new_attempts": 0,
                "reason": "no distinct synthetic challenger"}
    a = panels[anchor["identity"]]
    physical_ids = _bridge_samples(
        [r for r in a.select(Physical) if r.value("covered_alignment", "ivanka") is not None
         and r.weight is not None], "covered_alignment")
    measured = [{r.id for r in panels[c["identity"]].select(Synthetic)
                 if r.value("hybrid_alignment", "ivanka") is not None} for c in challengers]
    common = set.intersection(*measured)
    synthetic_ids = _bridge_samples(
        [r for r in a.select(Synthetic) if r.id in common], "hybrid_alignment")
    experiments = []
    def add(candidate, ids, scope, metric):
        rows = {r.id: r for r in panels[candidate["identity"]].select(scope)}
        first_attempts = [name for name in ids if rows[name].arms.get("ivanka", {}).get("status")
                          not in ("success", "failed")]
        failures = [name for name in ids if rows[name].arms.get("ivanka", {}).get("status") == "failed"]
        missing_values = [name for name in ids if rows[name].success("ivanka")
                          and rows[name].value(metric, "ivanka") is None]
        experiments.append({"identity": candidate["identity"], "source": candidate["source"],
                            "scope": scope.value, "matched_samples": ids,
                            "first_attempts": first_attempts, "investigate_failures": failures,
                            "recover_metrics": missing_values})
    for c in challengers:
        add(c, physical_ids, Physical, "covered_alignment")
    add(anchor, synthetic_ids, Synthetic, "hybrid_alignment")
    return {"needed": True, "kind": "development_bridge_not_holdout",
            "physical_reference": anchor["identity"],
            "synthetic_challengers": [c["identity"] for c in challengers],
            "experiments": experiments,
            "new_attempts": sum(len(e["first_attempts"]) for e in experiments),
            "action": "Review and run only bounded missing matched observations before choosing one coherent full campaign. Do not rerun successful arms."}


def campaign_manifest(report):
    return {name: run["source_manifest_sha256"] for name, run in manifest(report).items()}


def read_campaign(root, report, evidence):
    """One ordinary shared coordination record; no signatures or permissions."""
    path = root / "campaign.json"
    if not path.exists():
        return None
    pin = read_json(path.read_bytes())
    require(isinstance(pin, dict) and pin.get("manifest") == campaign_manifest(report),
            "campaign manifest changed")
    matches = [v for v in integrated_versions(evidence)
               if v["identity"] == pin.get("identity") and v["source_commit"] == pin.get("source")]
    require(len(matches) == 1, "campaign source/image unavailable")
    return pin


def qualification_selection(report, evidence, *, identity=None, anchor_identity=None, campaign=None,
                            cohort=None):
    """Choose a coherent work target, not the newest presentation pilot.

    Full-candidate coverage wins over partial campaigns. Among joint
    evaluated candidates use ordered measured qualification progress;
    ties preserve the verified incumbent or use a stable older-source order.
    When none qualifies for joint comparison, anchor to the verified
    performance checkpoint; otherwise prefer established physical work.
    This is a scheduling choice, not a claim of global Pareto optimality.
    """
    adopted = {"cohort": cohort} if cohort else {}
    entries = [(v, panel_from_snapshot(report, evidence, v, **adopted))
               for v in integrated_versions(evidence)]
    require(entries, "no coherent integrated image")
    profiles = [profile(v, p) for v, p in entries]
    target = identity if identity is not None else (campaign or {}).get("identity")
    if target is not None:
        chosen = [r for r in profiles if r["identity"] == target]
        require(len(chosen) == 1, "selected qualification image unavailable")
        selected = chosen[0]
        reason = "inspection_only" if identity is not None else "shared_campaign_target"
    else:
        complete = [r for r in profiles if r["joint_alignment_obligations_satisfied"]]
        def quality_key(r):
            measured = set(r["empirical_qualifications"])
            return (r["physical_qualified"], r["synthetic_qualified"],
                    {"QR0", "QR+"} <= measured, {"QT0", "QT+"} <= measured,
                    "QMET+" in measured)
        if complete:
            best = max(map(quality_key, complete))
            tied = [r for r in complete if quality_key(r) == best]
            # Do not reward a new commit simply for being newer.
            selected = min(tied, key=lambda r: (
                r["identity"] != anchor_identity,
                r["source_epoch"] <= 0, r["source_epoch"], r["identity"]))
            reason = "joint_evaluated_qualification_progress"
            if len(tied) > 1:
                reason += "_stable_tie_break"
        else:
            anchors = [r for r in profiles if r["identity"] == anchor_identity]
            if anchors:
                selected, reason = anchors[0], "verified_tag_anchor_no_joint_candidate"
            else:
                selected = max(profiles, key=lambda r: (
                    r["physical_qualified"],
                    r["scopes"]["physical"]["candidate_obligations_satisfied"],
                    r["scopes"]["physical"]["alignment_measured"],
                    r["scopes"]["synthetic"]["alignment_measured"],
                    -r["source_epoch"], r["identity"]))
                reason = "physical_evidence_anchor_no_joint_candidate"
    version, panel = next((v, p) for v, p in entries if v["identity"] == selected["identity"])
    # Scope leaders are coverage facts; do not crown a sparse panel a winner.
    scope_leaders = {}
    for scope in ("physical", "synthetic"):
        scope_leaders[scope] = {
            "qualified": [r["identity"] for r in profiles if r[scope + "_qualified"]],
            "fully_attempted": [r["identity"] for r in profiles
                                if r["scopes"][scope]["attempted"] == r["scopes"][scope]["expected"]],
        }
    comparisons = []
    for i, (left, left_panel) in enumerate(entries):
        for right, right_panel in entries[i+1:]:
            axes = matched_candidate_comparison(left_panel, right_panel)
            comparisons.append({"candidate": left["identity"], "reference": right["identity"],
                                "axes": axes,
                                "shared_alignment_samples": (
                                    axes["physical_alignment"]["pairs"] +
                                    axes["synthetic_alignment"]["pairs"])})
    provisional = identity is not None or campaign is None
    bridge = ({"needed": False, "experiments": [], "new_attempts": 0,
               "reason": "shared_campaign_selected"} if campaign is not None
              else bridge_plan(entries, profiles, selected))
    return version, panel, {"reason": reason, "selected": selected,
                            "target_provisional": provisional,
                            "inspection_only": identity is not None,
                            "campaign": campaign,
                            "joint_evaluated_candidates": sum(
                                r["joint_alignment_obligations_satisfied"] for r in profiles),
                            "scope_leaders": scope_leaders,
                            "candidates": profiles, "matched_comparisons": comparisons,
                            "synthetic_floor_triage": synthetic_floor_triage(entries, selected, panel),
                            "bridge_plan": bridge}


def _public_metrics(ds):
    metrics = {key: ds[name] for key, name in PUBLIC_DIAGNOSTICS.items()
               if ds.get(name) is not None}
    if ds.get("peak_ram_observed_mib") is not None:
        peak = rational(ds["peak_ram_observed_mib"]) * 1048576
        # Do not manufacture an exact byte count from a rounded display.
        if peak.denominator == 1 and peak > 0:
            metrics["peak_ram"] = peak
    return metrics


REPEAT_AXES = ("ram", "instructions")


def repeat_measurements(version):
    """Distinct successful same-image/input receipts and their measured costs.

    A repeat group is one canonical sample alias and input SHA-256 with at
    least two distinct successful terminal receipts. Values come only from
    published diagnostics: peak RAM in exact bytes and the retired-instruction
    counter. No assembler is rerun and no missing value is imputed.
    """
    groups = {}
    for case in version.get("cases", []) + version.get("other_attempts", []):
        if case.get("outcome") != "success" or case.get("input_variant"):
            continue
        diagnostics = case.get("diagnostics", {}) or {}
        values = {"ram": _public_metrics(diagnostics).get("peak_ram"),
                  "instructions": diagnostics.get("kernel_instructions_user")}
        if all(value is None for value in values.values()):
            continue
        key = (case["canonical_alias"], case["input_sha256"])
        measurements = groups.setdefault(key, {})
        pin = case["evidence_sha256"]
        record = measurements.setdefault(pin, dict.fromkeys(REPEAT_AXES))
        for axis, value in values.items():
            if value is None:
                continue
            require(record[axis] is None or record[axis] == value,
                    "same repeat receipt changed its measurement")
            record[axis] = value
    return groups


def repeat_spans(version):
    """Observed same-image/input replicate ranges, per resource axis."""
    spans = {}
    for (sample, _), measurements in repeat_measurements(version).items():
        for axis in REPEAT_AXES:
            values = [record[axis] for record in measurements.values()
                      if record[axis] is not None]
            if len(values) >= 2:
                span = max(values) - min(values)
                spans.setdefault(axis, {})[sample] = max(
                    span, spans.get(axis, {}).get(sample, 0))
    return spans


def ram_repeat_spans(version):
    """Observed same-image/input RAM replicate ranges, not assumed noise."""
    return repeat_spans(version).get("ram", {})


def _raw_base(row, tool, registry):
    ev = (row.get("unmapped_to_covered_evidence", {}).get(tool)
          or row.get("measurement_evidence", {}).get(tool) or {})
    image = ev.get("image_sha256")
    output = ev.get("conseq_sha256") or ev.get("output_sha256")
    if not image or not output:
        return None
    item = registry.get("base", {}).get(":".join((row["alias"], tool, image, output)))
    if item is not None:
        require(item.get("alias") == row["alias"] and item.get("tool") == tool
                and item.get("image_sha256") == image and item.get("covered_sha256") == output
                and (not ev.get("conseq_sha256") or item.get("input_sha256") == ev.get("input_sha256")),
                "raw base input binding differs")
    return (item or {}).get("score")


def _raw_version(case, version, registry):
    item = registry.get("versions", {}).get(case["evidence_sha256"])
    if item is None:
        return None
    require(item.get("identity") == version["identity"]
            and item.get("tool") == version.get("tool", "ivanka")
            and item.get("alias") == case["canonical_alias"]
            and item.get("input_sha256") == case["input_sha256"]
            and item.get("evidence_sha256") == case["evidence_sha256"],
            "raw version binding differs")
    return item.get("score")


def _put(metrics, key, value):
    if value is not None:
        metrics[key] = value


# Founder decisions, 2026-12-12 and 2026-12-15 UTC (see AGENTS.md "Counted
# later attempt"): for the listed version and sample only, a later complete
# success with the same image and the same input replaces the preferred failed
# attempt.  Every pin must match exactly; any drift fails closed instead of
# guessing.  The 2026-12-15 entries are the 66 physical 5b170c6 attempts that
# all failed on 2026-12-13 between 14:00 and 19:30 UTC, then were retried.
# A pin with replaced_outcome "success" is a founder-approved single rerun of a
# measured success (2026-12-18, "Rerun both"); its counted_outcome pins the
# rerun's own outcome, success or failure, which counts whatever it is.
COUNTED_ATTEMPTS = {
    # 2026-12-18T15:58:49Z "Rerun both": 6796a50 H404, single rerun of a measured success.
    ("5dd0d562e66863b35f5ab3580ee5e44ee265e845f58f743504b37211906e1daa", "synthetic", "H404"): {
        "replaced_evidence_sha256": "c4c1138d4f3b4827d53f3e32cf03c4287479a4ac0cbb67aaea607c7292d7ebd3",
        "replaced_outcome": "success",
        "counted_evidence_sha256": "61dacf9a485bbf6dc24ee0d78cd63af5120a3f39c2f8779b68095829baba54c5",
        "counted_outcome": "success",
        "input_sha256": "a8384553876411508eccf5b6edccbab795e2f6692bc30f95745a885a488403dd",
    },
    ("66d6acfbdd11e6a6b3e4a02cc147f39d7a896fb9f43a21b69680d4c988d78bdd", "real", "R128"): {
        "replaced_evidence_sha256": "81dc6c20b95fb73de8c80dbba04d20e8597ebf54f2e3333b002908bd5043b708",
        "counted_evidence_sha256": "cf1625bfd8f24e24010be19f770f85483187272a12cb08d9752167cc9d0bf44f",
        "input_sha256": "52a3f85f177c8031480812b785e58775374994ea9409fef66052f235cc2462b3",
    },    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R094"): {
        "replaced_evidence_sha256": "98c4d8daa78d430be57893293d8023d9d380f62a49a62ad13161fac54534b635",
        "counted_evidence_sha256": "cf782735ab1a20784dc6f9b5f067ca7535139df46df47f8d456fe19de21b9bb1",
        "input_sha256": "da0462f5f9e46b6a30fc138393f4e6999c2d314b4190c1edf871d3a57c951033",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R096"): {
        "replaced_evidence_sha256": "5eb42ec5a455e12d255df125369459098fb2bd97a2c8c080dd18cc97f774a75b",
        "counted_evidence_sha256": "b36ed031ac0e8a9beff8b70269945502ef9e05cfa6941be897d1c9010af45368",
        "input_sha256": "035318afa434e81c058f1570f339b82ebac7f2c11e1281060c05c2e14e2ba35b",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R098"): {
        "replaced_evidence_sha256": "cc73da67f43b542c3a80f12252156c063d43831df4728bc4b5cfc448640428e8",
        "counted_evidence_sha256": "a2c66f0bfd2103c7ffb1b9a73d64bff7b302b5cc8897bfd4455cd0c39af2d827",
        "input_sha256": "53dd65d7c2aeb5b0eaa1b1219f99b17c35550be1393c5cb5503ed81c74e4360f",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R100"): {
        "replaced_evidence_sha256": "0c40b4c3f9e26fb4e9a25a1e9484965a52a7b1ab2b7ce6899e39ac9328791a6c",
        "counted_evidence_sha256": "c103bb67f30f87ffccea7e62d0af1f0dbcbdd7e3716f7f54dd06fb0d6145a131",
        "input_sha256": "1ec92a697515b410f548a1231b996270208bccdd345375373c52500d50e219c3",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R102"): {
        "replaced_evidence_sha256": "074baf3d7b5075685c89cd9a5336d2ed71c4ad3348840a178259c1e7657befbe",
        "counted_evidence_sha256": "ad8d52cd63ce40d5aab5c30721826ef643a18891bc44f06fd08f9c2a198939ee",
        "input_sha256": "79d4214f775d98e12d01e20983a20f7c7459c087b595557556658a4ac1c1eeb3",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R104"): {
        "replaced_evidence_sha256": "d51d5c9c16de5a02212d42387d87da733a7307a2e2cc65f6c08cf3938a0c067a",
        "counted_evidence_sha256": "085f3663cd87bea8d8f48752dabad076ded1c2892882dc996a4a3fd09ec8d705",
        "input_sha256": "bed010b1845c5654614e81267b9c300806b43b5b2af727b17e1e2e14553b874e",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R106"): {
        "replaced_evidence_sha256": "5f37e6c3bcd69947dffa7fbac52de6219603d82f7a5fe10aa3dbb1a36c86f884",
        "counted_evidence_sha256": "3a322d5f5b2f0015151f570fe69ebffdf0530f363d4a5a259f6c131a618298be",
        "input_sha256": "120b88bbe80a8f02f7c59071277ed942fbf376ad8a24c37e1f48f0e272b6f875",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R108"): {
        "replaced_evidence_sha256": "e2d574b4cb1659ecade84782cbae747e13ecb73f4bfd6bc1c5cd82c1e311738f",
        "counted_evidence_sha256": "bcb151216b6efe9a632c5ae88c3ce93216f05c9822e4a34c4a9ac3f334607c83",
        "input_sha256": "1110de789335c148c36290e5bbc25d8704dcb05d68ec7b0717d8b5ac8fb1f045",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R110"): {
        "replaced_evidence_sha256": "f429677ecca11c63935e51cc89d7a0715a53642f7a6bc4da5a2e7dd6a43c9a46",
        "counted_evidence_sha256": "d0eed258dd511d6c9237a1465b162f07ccdeec4b35230f10ba682d22db929916",
        "input_sha256": "027a1158ffe3e45d1f23a74e74e8b55618a1846397d2b9d2689c6e52e90c036e",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R111"): {
        "replaced_evidence_sha256": "88156b01c97ffb986f079707b5bcfad03cc9e346ec268ce5be4f2d133fcf4db1",
        "counted_evidence_sha256": "b5c47249ad776281348fc400b1f64fdad9cb626fb2af4d990c2a5d2318951e9a",
        "input_sha256": "3d300fd7b1fa791c17613af415d3329ab0102e99a69b852940bdff1fa7a4e57d",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R112"): {
        "replaced_evidence_sha256": "dde2d3118010874d8139333aa615b1a8bdfd099c9c3552355bc9f43346aab368",
        "counted_evidence_sha256": "28d75b98fc51a1b2020e25dcf29da74d109993b233d5b914dafbd25eb84a034e",
        "input_sha256": "3fd89d57333e791b946c23172bcc1a685d9021ee7d065b67517230e52c5bd72d",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R113"): {
        "replaced_evidence_sha256": "3ff05ad4ce1db61c7226791b980debdcc972376b71a181dcc6843d039a097078",
        "counted_evidence_sha256": "df92db04d9fe8b88be888f2d0b53bc07dc586ace94c2771293e0413f4a55ef4e",
        "input_sha256": "952a6f1dcf08e082a3081d975f91cf1284bdc1cbe2fdea1e24ccce73d80c23b1",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R114"): {
        "replaced_evidence_sha256": "e402cb6938d7a7c6366ee8152878ae6cb17089ce3cc90524d969c59ea2b688c1",
        "counted_evidence_sha256": "e4e99aee0b62fdd498d70f881d86129bcbf7a0c79101f9d9d1e106f398abdd34",
        "input_sha256": "fb0a2c5fa6aac7c6bbc28461589f7e6e71f9e6eb3c48caf9fb8220cd982d2ffd",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R115"): {
        "replaced_evidence_sha256": "6347e40467c2747dc750db58fe2b876192dff2f48c0d3f9923cf584b1be35974",
        "counted_evidence_sha256": "3001f0c5b0023d9ad89ba7985b585164221471d756fcd1e9124033e934ed146e",
        "input_sha256": "71e665e10a74ca3714a33e47eb09be7887248497b10830002bfe31d51ff6d251",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R116"): {
        "replaced_evidence_sha256": "f46bffa76bd973e0101b565d2452c8c1adc8c0d76e9d59ea6a690203007b18da",
        "counted_evidence_sha256": "dcc8290bdfcbd946dcd52bf017823f8510d6cbddb5f01b86a4a56443f03b6159",
        "input_sha256": "e545ca65b6ab47cef0113c0c7eec1fe6c51a0df9d6cfd8de64eff6fece4120ea",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R117"): {
        "replaced_evidence_sha256": "19440b6e2d6de4be439260038c567913ec9902cb9c3c3d8b75dd1ea994d35b81",
        "counted_evidence_sha256": "6c42d65ebef12a8d7faba32de3c73d6c1ee18a1cd0e2f5e34d5373812d21ae02",
        "input_sha256": "c41084ea680dc052c8465274590bc62d4f690b3fbea63e95cd9776048610fbdc",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R118"): {
        "replaced_evidence_sha256": "8f72c6d89998f33b410c8b98f2625296cdb4a78360718dd1cf75397d16c4e281",
        "counted_evidence_sha256": "cb0e662a06d68fccaa7286703718bf8f68ef32a7179857240212be428a99be6a",
        "input_sha256": "2270747ef37be25adfa90c2c86c476ada7006bf9147c5b1e8087fabea0d24712",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R119"): {
        "replaced_evidence_sha256": "cca7627c430ef586a4e3d3a6406a45fab99527b68902c9cd0c47e40fd68e7986",
        "counted_evidence_sha256": "7f44005c35729e8694c716738965c165fec8905e1b59d70000579f1039f4471b",
        "input_sha256": "e4d2e36cb2617636486e36f6ad0090928e485632f5ce1404138613efe17a375f",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R120"): {
        "replaced_evidence_sha256": "d59d83171f826150c9008f1c527defd8519100cb9182e982e64dfa7eeba95ae6",
        "counted_evidence_sha256": "35029581978ccb4e2653112335de8e318da3745ba826d37b1ae2bed318ddfc11",
        "input_sha256": "5339cf62860c1cc8c6fc97ed9ace20b66b92d2510851b1a3940be37624c0f867",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R121"): {
        "replaced_evidence_sha256": "e6f87554753d9d583683d245908cfd1acb2459d435d73a5ff14b7dc9837d3cf4",
        "counted_evidence_sha256": "c91339096bd01d31ca800a71bcbdeb026fe0fbd365473db2d241abd70a9dfd09",
        "input_sha256": "d216dac1905b0a766c8695b6508265035b92e9c617215ae77eeea28134524d4e",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R122"): {
        "replaced_evidence_sha256": "96092848c41aed3c5e9af8501b2b7954803e90b7691c780b9f1c6719e4660749",
        "counted_evidence_sha256": "cc3b691a5f1142823f800dca48653c182fd219ba82c3dc2df0db4e6a19998a69",
        "input_sha256": "2a3bacd55e8646a3c209799bf805f8c784f60face82f9addbd122d8a81cb9ab3",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R123"): {
        "replaced_evidence_sha256": "e21392ae3317a080622838af46e2906c5e6e60db661caf76df9c6e5aac47ce4a",
        "counted_evidence_sha256": "c05eb548bafb1c1a168b8f36cc64d343729086b9567faf330fddf031e7ebdda5",
        "input_sha256": "eef984bc6e14d59001e25d0b229f3c91fc6bb3c8da7ff071cd44e29c25b8afce",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R124"): {
        "replaced_evidence_sha256": "a1a04f6b0e03ea77568c064ae3d6927ef57275465f8c1ffd4b35d0d47b9f12f9",
        "counted_evidence_sha256": "4a36960851458cdec993085fda6ca489226326a610f3424c095c64fa243f3f4d",
        "input_sha256": "82538f77fc8047240f2cc89a323d66704ec328899c816d31d8031a0aeb250858",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R125"): {
        "replaced_evidence_sha256": "cf961b107d8f894b2a3521b63b37ace989839005bff434d62567006eb08db3cf",
        "counted_evidence_sha256": "083e59776c8ee72690f5c495173aa3ce2d581bf8bca961b7ba1a2f990285a194",
        "input_sha256": "65cca9104b03ab2f0fed2474f74b63548b82286ce221128995f5b2c1e4f8928b",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R126"): {
        "replaced_evidence_sha256": "c19c21fc8a928c97f17ba8d3968fb04c33f431c2c98d74cb692ce4a2a92eff53",
        "counted_evidence_sha256": "d2ed4f1f57e4deba92746472faa335171c310b00e8c6c134a9902186a100f6cb",
        "input_sha256": "ec66de952d71df9f7efcfb88e79b5af1e9225f866362189dc7eb4ed019c0a533",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R127"): {
        "replaced_evidence_sha256": "12855122c8c07df966275976b32479a9dc0aabd3b4e12f5b75ab2367ad407172",
        "counted_evidence_sha256": "17c10cbd25bd6c00c9d73750259e47847b39e73ce71ef44835c6c3e1643509bb",
        "input_sha256": "1bf2f2c407c5945bc7f31b13b5c8847274d657ddd31dcf1df4e5e91623f79001",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R128"): {
        "replaced_evidence_sha256": "5102dfcbe8aa94bd94b35acaa3343245f26f66d376683c9dfa5cf0ad8e140d20",
        "counted_evidence_sha256": "9b6082563727eb1e8b13bf4ced94a36cdeb48f183099a2fa759f41bba1b119e1",
        "input_sha256": "52a3f85f177c8031480812b785e58775374994ea9409fef66052f235cc2462b3",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R129"): {
        "replaced_evidence_sha256": "ab21d8ce24d2edc67622232472a26113bee9ab6930694d520711b704b24c79f4",
        "counted_evidence_sha256": "baa8c8661f4bbfd735a459a597e2c31e29a536bc2c9846060bb5e1dd9f1da04d",
        "input_sha256": "57d4035154beb420350db1f5e3ab418e77fe99c982dc2f7a4bafc11762a85a81",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R130"): {
        "replaced_evidence_sha256": "929af4caf0d56a29750922a50578211040b80bc60f31e424834556c0a9539529",
        "counted_evidence_sha256": "6963608ca4d0850ed0cd67187bf82e3433e9eeb3485d5bce246124f0b4511be7",
        "input_sha256": "fbe975602a0419137da9a6f055aeea36963abd31b6e8bed5abe6f941ef61b7c8",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R131"): {
        "replaced_evidence_sha256": "0d3ad2f3d89e2c5c61d27a981b61c6e6c14acb75f22af30f7e9a3435485c9c52",
        "counted_evidence_sha256": "55f90f8f77c277ec9b42ce2de3b3c347e39abb6fb0d528c6f603c9731528d14a",
        "input_sha256": "d72a3310f0ec26852131588245602784f197d2934e846e207bf50f4d577b31e9",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R132"): {
        "replaced_evidence_sha256": "efd3aab0548f8e7391cc6f1c8578b05c964915c8430e6bee2000a072cc136dc7",
        "counted_evidence_sha256": "8eff2832ff9c745b0ffda1b6d14620af7f247d358345152af1872b543f79aa71",
        "input_sha256": "f3075a9749a68dba48f11cbf5f9961b9022238ee9a9edb335d96e27a3e51af57",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R133"): {
        "replaced_evidence_sha256": "e26ebabc8160cc9c765c1a911fcbe408a4a9b01d831c7c7773e156b74b9e5574",
        "counted_evidence_sha256": "9b7ad3b8b5b2edbaf42dcb6a1f503901fbc0cf6708a53c979d09bbe979f3172f",
        "input_sha256": "8ee623f09a2467893e322840aae60a0c3f44feff34e6b03bc797b4b67de58572",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R134"): {
        "replaced_evidence_sha256": "1af317fb401929d439727efb1d024dc815b4cc72fe64daed9a9c913227a27560",
        "counted_evidence_sha256": "f2bed0c844e50cf47736f13795a58e791e465fe18f3d781acb5aed2250970b06",
        "input_sha256": "6d1bf8b6f244dd731c4675548ccc9b6c04c70ffd9a48883f82ce540db7d5a679",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R135"): {
        "replaced_evidence_sha256": "2de820e1dfa914b711c5bc2fc22e855aaebe0815b1f80764a3ed7035769ea68c",
        "counted_evidence_sha256": "a963c8f9edd71d0cf3546875d8d2c75d5080a633c619636643b634d0cc634f3c",
        "input_sha256": "884c4bcf3562c1a26ccc4df2c770fb1b9d41cef18c077aab4410b43082ecc7b5",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R136"): {
        "replaced_evidence_sha256": "21f28c36e4162735cfefa0a365577a152dcc26f6715f58b9d6621032d75f5354",
        "counted_evidence_sha256": "2631f644860b54d9a8551dd91ee6e5e4d3e6e5172e7e5ac8299acbe47e1c0608",
        "input_sha256": "53cb38450ecb29de4d9ae5a47a53746b902b078c10925699fe927bdf47973fa0",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R137"): {
        "replaced_evidence_sha256": "016ff3b30eb7bf765cbf35e0701454a88257f4d723c7587b31028a7291d0eefa",
        "counted_evidence_sha256": "2b4acad8f0123f5c74d38e86890f6b20f027e64b984de35c8e6a4b781ff1b9a5",
        "input_sha256": "2a078e1ca12b165383b500c887bfe531578e9ed5a04441c79a855a7f8980f217",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R138"): {
        "replaced_evidence_sha256": "789c617b7095ee5ddce63647f150d9b535689c86bf4b66501f151aa329f00692",
        "counted_evidence_sha256": "ed96326de713daf7506121db0fcd8a0e6e9903e17cc430e122d451171df2603c",
        "input_sha256": "2c4ba4a60d25e6562d864b8968d017ea2b888c3dda7bee6a5021d52b0493b275",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R139"): {
        "replaced_evidence_sha256": "cc8d2dad1a2c949babbddadb4973f80d7bcbf2f48a88eff25f2e02c09db9ef98",
        "counted_evidence_sha256": "dfddaeb3fae02b802568d1906eb83eb471a634d7dc79d08775f358367fcd1d5d",
        "input_sha256": "50ed8ef2bd10e1ec15943227303ae98ffc8b2250a0f6f34bf8def44e0fbb5cc0",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R140"): {
        "replaced_evidence_sha256": "f5f4fabffd7611df0157d3ece43ac19d87363a68b6edf508adecdc65995ca0e5",
        "counted_evidence_sha256": "4a249cb6e00571d5e27a31722423370211fc1f7187376761822810513b5d84c9",
        "input_sha256": "26bd9995ea64aa6d6f22bfaed4724ef7e6d720d85a41968b02d9f3b3e0576147",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R141"): {
        "replaced_evidence_sha256": "a3f7e64381f3d228ba51dca6c9da3a25192ce28f513043dd61b40ffe923ff74d",
        "counted_evidence_sha256": "a2867caa32eb1e745541dfef691d6d742321e5bc6f498e29111d980513495f17",
        "input_sha256": "35ef6e74a1a4856b19c92568e7dcb83f718fc32a13ee134682171524fc9afab6",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R142"): {
        "replaced_evidence_sha256": "512aa5f169655276843929131b79b02e8ab019f04f57285286276a69fe14c734",
        "counted_evidence_sha256": "1579fe5f53fff6f2ae0de31037b18861882829df476865375b778266c2913453",
        "input_sha256": "020fe57a702ef4fab0299a0b24384238497d42c057f1b226fddc86410eab4f54",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R143"): {
        "replaced_evidence_sha256": "a8e9e204dfee6727f9d40f3ad484be3a31956f01c7c4d71cf2568e6be9c023cb",
        "counted_evidence_sha256": "ea27ffb2997fb01db93b2b1f4b1224b571c55f8e7011fc6530e4f5b153b829cb",
        "input_sha256": "1198dd6d75fe0504810debf44b37cbf0127a645d3e286f194b29db2cd83f30b2",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R144"): {
        "replaced_evidence_sha256": "ae9cb88d324462180507231aedf1e492367ae9f11b0f6f1c3a181e50b40ad091",
        "counted_evidence_sha256": "c210b5ea04cec7673c83b13e794da4cfc63970600f29d110e2f862e149c604b9",
        "input_sha256": "cf42085c48143c8ec1c88d929d5303d0c1753637651c03be534d22ac2220105b",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R145"): {
        "replaced_evidence_sha256": "58bd30afdc71314cffef69b9433a8a34d3c6e38fa52daad37a79b2d4291157a3",
        "counted_evidence_sha256": "4f1f33cdcf349e13bf6e9838c451c5b27a0b8f52923b77204a80ceea3fc5eed9",
        "input_sha256": "3699cfe92f9232814b4758bb423fc9d310f2e1b7942c82099a3590cf8cac624e",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R146"): {
        "replaced_evidence_sha256": "de222498e19e139c674fe5222698e5629a3fe8ddf1c278e4436ff17d297ac615",
        "counted_evidence_sha256": "8f45d98a6cffc167e593cd8240f5a134ec4de656e351df7099f9989d36f53a1c",
        "input_sha256": "52d17b17c7a6666e6195da7e5143cd9e61f01065eecef8cf585b8d0460fcffd7",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R147"): {
        "replaced_evidence_sha256": "36b57de7691726e715618e76378e219e05b63c7d25637ead8b17fb08c75534b9",
        "counted_evidence_sha256": "dcd0c60ec72e479f9ca10299f6ff982057464ab96e1693451e53d7a93a0546ef",
        "input_sha256": "9df3fdd7bf3ee7ac44a1f8a6af7cff8ecea80b0c96dbdba683f7d8c2a3423e4f",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R148"): {
        "replaced_evidence_sha256": "02d950814fc99d84fc59b5b4cec41edaf2bc0117097adab4e787f5583fb7f5fa",
        "counted_evidence_sha256": "75daac8d825b5858d3ea2f2c3cabe97d031a384eb9c476de3148a5c89c27fb6a",
        "input_sha256": "14b84a7026e1b4db18ed22131a777468a0f0013c7cd040e9db1c38721b5d65dd",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R149"): {
        "replaced_evidence_sha256": "d2ef4a05562bae618e28ac3c3905ec4452d0f63784d29d8ea37cc48905dc2f60",
        "counted_evidence_sha256": "29103ade2e48047d2a23ae78ba7d6b570065b5d5e30395db550071bccc67f334",
        "input_sha256": "9b304907bfecd2a8e761c1e26d6aee85478e462945b18ee4e509ddd3b955432a",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R150"): {
        "replaced_evidence_sha256": "1ec615f8a1e2d8cb58ec9691cef07d418f2e3570d152fb69938d1fe93a4b59b9",
        "counted_evidence_sha256": "4038f85da83729c7298bcbfca6bce4efa1e4668c18a6f2caf372c1d08b919969",
        "input_sha256": "e2f9b3b80be80c72be2b538b47bb46d02aefa2aeb501f67b0366c0dc2de1d74c",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R151"): {
        "replaced_evidence_sha256": "1a5bc4f9332f6b261607092287b3ae840fb72555b9f7f58c7be6ce2b245c9df1",
        "counted_evidence_sha256": "9a7fe2ae9c8cf12ef58c6d13084ff46eadfdf4457ff9f8e5907a604bac45b045",
        "input_sha256": "2197c797d39528e5c0b782d7c15085b36d006e4c40e42aad216630a94b7549f8",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R152"): {
        "replaced_evidence_sha256": "b8e23fe71846d196149f3f1a9eb74d5375cdd976fe62e0337cdcbaffd1491f31",
        "counted_evidence_sha256": "4955a3345deb443018cff3b17659f1c26f374f9ebc8099e18377a751420fee9d",
        "input_sha256": "44685fb08d5b522e8424fa0774197550f984058beceaed75857c8a29ebd5fc7c",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R153"): {
        "replaced_evidence_sha256": "8100af50258ca2f16ffc4650db7dcb64650ff9dfa4515d1e8acde72e7d0b2527",
        "counted_evidence_sha256": "cdcb94659a995512f175ae5cd2314854f2d28ead494cd1036d67228a566c5825",
        "input_sha256": "400521ff9c909d3d34141c7553cdee07b24f92e9dede0d340b86733c3e8cd3ba",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R154"): {
        "replaced_evidence_sha256": "266667400da01ac9bb0b2afcf7b586d6d693ec647057876713fddc94863561e3",
        "counted_evidence_sha256": "8c8e9a1d09414f3fc7c1a2de64dc8617fa6bd4b77e6a8c521efa9d4589de5b14",
        "input_sha256": "c6e8f8759f28a1ec04ab4162f2f064ee7e11ca32865231cde2d05ee781a4e2e9",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R155"): {
        "replaced_evidence_sha256": "9c2fbfd40ff24654c80e073b9033745523e2e01bd80f002708d9313d6eb0e7b0",
        "counted_evidence_sha256": "abf1521f2a664a86d8ce0a1ad0c3a29ebe00330352ff1b907a8d74b2b8a04cdf",
        "input_sha256": "c3c255fcd7172e4b1a1873cbee68bf9f40cf662bcb7ea468c8e79787f65e235f",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R156"): {
        "replaced_evidence_sha256": "73e74aa2208e7869625fa1f8ab048232e776d95778a22de2f0630ac683a76d11",
        "counted_evidence_sha256": "4bc27636f34ad3433ad746c75c481f7dcc060a522fcf438edcf4a815ff01c5df",
        "input_sha256": "3419bc367c7868038669bf0e10cd32ccd09ef3b567be366f80467802aaf42e01",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R157"): {
        "replaced_evidence_sha256": "b401c80df41085b72d02727fc3dca779bc378d18097300b61e489671f7e37d15",
        "counted_evidence_sha256": "0ddba34e3853348a8f30c6bb67cf757a3191ed801aa25789825335cc629eed21",
        "input_sha256": "b58b4a905777ffd52763322291ef592ad41a35506fc2aedd1ab43971cd739ef7",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R159"): {
        "replaced_evidence_sha256": "7f435b84eb4ce09ef502bd1c570f85581bb541bf631638b83db9c25b9cdc2dc5",
        "counted_evidence_sha256": "20e01ce786ddaa3cfa777b331cf4207f17101f0f6f330e34c7030607ab5c257f",
        "input_sha256": "e1c87b22739fe75897343a6f6fb616ee939c6156c401248a6f7b4ad2073ec7cf",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R161"): {
        "replaced_evidence_sha256": "cfe500f222b84eb9423f7ca8f9e93544f42eb2b09fc7084f9a1b69488886eecd",
        "counted_evidence_sha256": "1c867e23efade7a1b8f21ccb1a25dd462f87e731d888fa9483a2e6583e2bea31",
        "input_sha256": "012248b53948e4960987075a7bc784132264dd6fee8acc4ca4c5080ba59c9521",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R163"): {
        "replaced_evidence_sha256": "66b6b11333271c5535a02b8999bc2a8a0ca8db481161e982a5c6fb611eb97865",
        "counted_evidence_sha256": "217b25775a7ef50fe513b4399f6cd8bdfef7d5350af961863cf217d25b980fac",
        "input_sha256": "7fe6b24360be64081215a6604ec9a702517be0e036ea2e390163e548105045d5",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R165"): {
        "replaced_evidence_sha256": "02af3414cc7a482b6654c8abd6eb8b2a316bf427d38b709511fa2200a94cd219",
        "counted_evidence_sha256": "1f816dd50569cf409064062cbb44c8fa90c4079caf9ff850257a7b710f3d12fb",
        "input_sha256": "7668d68d684811e7c6f51eb884d7d26a20058287f486083dc07f0a58f6336b76",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R167"): {
        "replaced_evidence_sha256": "893cebf4579f7f0dda94ed7e540167f4a4faa00ab88ff44b981a6a2571a2ff72",
        "counted_evidence_sha256": "9ebb8446fb5c844c5fe385906e0f7a92d89ba31ebe44d2042a1fe2eea3a22c3a",
        "input_sha256": "ca7c9c4a4b36ff3a82e17a25012d7633301ba2704f60b8b83f986aa915dc1779",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R169"): {
        "replaced_evidence_sha256": "b9efcea3216ff5f1e25f1ea618f94816e57bd85a75a0297079e6145748e06168",
        "counted_evidence_sha256": "72d87cd5c6df7fc99f442393ffcf98be16d5c96ad1c3e166991fdbb542064005",
        "input_sha256": "5a9b5c30b7bb33a5eaee2bddab18c4a4af9893210fc1292d67bd773593861cfc",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R171"): {
        "replaced_evidence_sha256": "aea174daeb686a17cfff6e9bd5ac1ad316daa08dff07cd2b7593fdc1c6f0d0d7",
        "counted_evidence_sha256": "9d03dde41276bea13add4678406e714caeecc15419cf5ffd73e1805fe453eed4",
        "input_sha256": "eb561b534c8909724c8a3afdde21b7c93f00530c299b1a9e483236c28deb34cd",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R173"): {
        "replaced_evidence_sha256": "f286f7d005ade84eaf49e5e0342fc16d88570809363dbcc78d39e772bb9e0f64",
        "counted_evidence_sha256": "ac552cb2303f8315d0c46083907082641082e590d69eec4a87dcf23beabd171e",
        "input_sha256": "381d3bbe3a669855d62d5cc7fc487d51ecb688b09386644696a273b7e51f49f0",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R175"): {
        "replaced_evidence_sha256": "e996397cce4d4ecd2d1143dc170b4512e3e6378778480c221656d7dabaa9ae81",
        "counted_evidence_sha256": "00d0a49517ca13cdb637229998c6d8d9a937e7e564c597f35ad97275755aac96",
        "input_sha256": "8fdef4ba6ef8d831dc8c50b3bce8b1a0cb3fd47de4b823e11bf2523d07680950",
    },
    ("726384203cfe9eef682a16620b35b5a31204af50a19be3d00dabd62e5716fcff", "real", "R177"): {
        "replaced_evidence_sha256": "0573e235074170a252d4940228bd619cd4d1ce65fc773ac51ffd4724f889ae5f",
        "counted_evidence_sha256": "d15459b21a5d0c06af43e5c602ab9cc1dcb07aa639e22935ed66650027773f37",
        "input_sha256": "0a606a7ea712269d75d8cfd771983107b693e69abc7602d1e8eaa1d58b785b75",
    },
    # 2026-12-31T21:35:37Z Lemko, of f6a9b22e's R038 (timed out on the busy storage
    # disk, output identical to 1efc0e23's passing run): "keep the rule, but make
    # exception for this sample". Its fourth try, on the fast disk, counts.
    ("820c6e7db90ff61be7bdad11b192511906c8ebe7bd3391ace44d2940f51a5310", "real", "R038"): {
        "replaced_evidence_sha256": "e11b3fc7630a7fbfc56f34fcf8336cb0a5373e8e6c2839e09c643bace84843bc",
        "counted_evidence_sha256": "7c516d0eeda8c255de57220aa3d029a82411c75def151837baa80adc084a1259",
        "input_sha256": "87b89525870645a46295cd697c2f9a7f2a624170731cf58080152dc7fe633a61",
    },
}


def apply_counted_attempts(version, cases, decisions=None):
    """Swap in founder-approved later successes, bound to exact pins."""
    decisions = COUNTED_ATTEMPTS if decisions is None else decisions
    out = dict(cases)
    for (identity, cohort, alias), pins in decisions.items():
        if version.get("identity") != identity:
            continue
        current = out.get((cohort, alias))
        require(current is not None, f"counted attempt {alias}: preferred case missing")
        require(current.get("evidence_sha256") == pins["replaced_evidence_sha256"]
                and current.get("outcome") == pins.get("replaced_outcome", "failure")
                and current.get("input_sha256") == pins["input_sha256"],
                f"counted attempt {alias}: preferred case changed")
        later = [a for a in version.get("other_attempts", [])
                 if a.get("evidence_sha256") == pins["counted_evidence_sha256"]]
        require(len(later) == 1, f"counted attempt {alias}: later attempt missing")
        later = later[0]
        require(later.get("cohort") == cohort and later.get("canonical_alias") == alias
                and later.get("outcome") in ("success", "failure")
                and later.get("outcome") == pins.get("counted_outcome", "success")
                and not later.get("input_variant")
                and later.get("input_sha256") == pins["input_sha256"],
                f"counted attempt {alias}: later attempt is not a matching success")
        out[(cohort, alias)] = later
    return out


def read_cohort(root, report):
    """The adopted intent 024 synthetic cohort, or None when not adopted.

    An ordinary shared record pins one complete P1 admission selection
    (every parent witnessed by a non-candidate assembler). Returns the
    replaced parents as signed-manifest alias -> replacement input
    fingerprint. Nothing here chooses inputs; it only binds the selection.
    """
    path = Path(root) / COHORT
    if not path.exists():
        return None
    pin = read_json(path.read_bytes())
    require(isinstance(pin, dict) and pin.get("schema") == COHORT_SCHEMA
            and pin.get("rule") == "docs/intents/024-reconstructable-synthetic-cohort.md"
            and pin.get("manifest") == campaign_manifest(report)["synthetic"]
            and isinstance(pin.get("selection"), str) and Path(pin["selection"]).is_absolute()
            and SHA64.fullmatch(pin.get("selection_sha256", "")),
            "invalid synthetic cohort record")
    raw = Path(pin["selection"]).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin["selection_sha256"],
            "synthetic cohort selection digest differs")
    selection = read_json(raw)
    require(selection.get("schema") == SELECTION_SCHEMA
            and selection.get("all_witnessed") is True,
            "synthetic cohort is not completely witnessed")
    rows = selection.get("rows")
    names = [row.get("parent") for row in rows] if isinstance(rows, list) else []
    require(len(names) == 464 and names == sorted(set(names)),
            "synthetic cohort roster differs")
    families = {row["alias"]: row.get("family")
                for row in manifest(report)["synthetic"]["samples"]}
    replaced = {}
    for i, row in enumerate(rows, 1):
        alias = f"H{i:03d}"
        require(families.get(alias) == row["parent"].rsplit("-s", 1)[0],
                "synthetic cohort does not bind the signed manifest")
        if row.get("status") == "original_witness":
            require(row.get("replacement") is None and row.get("original_witnesses"),
                    "invalid original witness")
            continue
        chosen = row.get("replacement")
        require(row.get("status") == "replacement_witness" and isinstance(chosen, dict)
                and SHA64.fullmatch(chosen.get("input_sha256", ""))
                and chosen.get("tool") in ROSTER and chosen.get("tool") != "ivanka",
                "invalid replacement witness")
        replaced[alias] = chosen["input_sha256"]
    return replaced


def _replacement_cases(evidence, version, replaced):
    """Published measurements of exactly the adopted replacement inputs."""
    found = {}
    sources = [version] + [v for v in evidence.get("image_versions", [])
                           if v.get("tool") in ROSTER and v.get("tool") != "ivanka"]
    for v in sources:
        for c in purged_reruns.counted_cases(v):
            fingerprint = c.get("input_variant")
            if not fingerprint or c.get("cohort") != "synthetic":
                continue
            alias = c["canonical_alias"].split("-", 1)[0]
            if replaced.get(alias) != fingerprint:
                continue
            require(c["canonical_alias"] == alias + "-" + fingerprint[:16]
                    and c.get("input_sha256") == fingerprint
                    and SHA64.fullmatch(c.get("evidence_sha256", "")),
                    "replacement case binding differs")
            key = (v["tool"], alias)
            if key in found:
                require(found[key][1]["evidence_sha256"] == c["evidence_sha256"],
                        "ambiguous replacement measurement")
                continue
            found[key] = (v, c)
    return found


def _replacement_arm(version, c, multi, registry):
    if c["outcome"] == "failure":
        return {"status": "failed"}
    require(c["outcome"] == "success", "invalid replacement outcome")
    metrics = _public_metrics(c.get("diagnostics", {}))
    _put(metrics, "hybrid_alignment",
         _raw_version(c, version, registry) if multi else c.get("covered_score"))
    return {"status": "success", "metrics": metrics}


def panel_from_snapshot(report, evidence, version, cohort=None):
    """Project only exact selected version and original rival measurements.

    With an adopted synthetic cohort, a replaced parent row holds only
    measurements of its adopted replacement input, for every tool; an
    unmeasured arm stays absent (never borrowed from the original input).
    """
    from benchmarks.raw_multitruth_alignment import FAMILIES

    runs = manifest(report)
    registry = evidence.get("raw_alignment", {})
    if registry.get("revision") != "hybrid_raw_multitruth_final_v1":
        registry = {}
    replaced = dict(cohort or {})
    adopted = _replacement_cases(evidence, version, replaced) if replaced else {}
    cases = {}
    for c in version.get("cases", []):
        if c.get("input_variant"):
            continue  # a replacement input cannot alias an original case
        key = (c["cohort"], c["canonical_alias"])
        require(key not in cases, "duplicate version case")
        cases[key] = c
    cases = apply_counted_attempts(version, cases)
    data = {"physical": [], "synthetic": [], "rows": []}
    for cohort, run in runs.items():
        scope = "physical" if cohort == "real" else "synthetic"
        for row in run["samples"]:
            alias = row["alias"]
            data[scope].append(alias)
            arms = {}
            multi = cohort == "synthetic" and row.get("family") in FAMILIES
            if cohort == "synthetic" and alias in replaced:
                for tool in ROSTER:
                    if (tool, alias) in adopted:
                        arms[tool] = _replacement_arm(*adopted[tool, alias], multi, registry)
                data["rows"].append({"id": alias, "arms": arms})
                continue
            for tool in ROSTER:
                if tool == "ivanka":
                    c = cases.get((cohort, alias))
                    if c is None:
                        continue
                    if c["outcome"] == "failure":
                        arms[tool] = {"status": "failed"}
                        continue
                    require(c["outcome"] == "success", "invalid candidate outcome")
                    # The signed version publication has already bound the
                    # canonical alias to original input; require its pins.
                    candidate_input = c.get("input_sha256")
                    require(isinstance(candidate_input, str) and SHA64.fullmatch(candidate_input)
                            and SHA64.fullmatch(c.get("evidence_sha256", "")),
                            "version case evidence pin missing")

                    ds = c.get("diagnostics", {})
                    metrics = _public_metrics(ds)
                    covered = c.get("covered_score")
                    _put(metrics, "covered_alignment" if scope == "physical" else "hybrid_alignment",
                         _raw_version(c, version, registry) if multi else covered)
                else:
                    if tool in row.get("failures", []):
                        arms[tool] = {"status": "failed"}
                        continue
                    ds = row.get("diagnostics", {}).get(tool, {})
                    covered = ds.get("covered_alignment_score")
                    if covered is None and row.get("score", {}).get(tool) is None:
                        continue
                    metrics = _public_metrics(ds)
                    if run.get("alignment_revision") == "uncovered_whole_seed_max_v1":
                        _put(metrics, "covered_alignment" if scope == "physical" else "hybrid_alignment",
                             _raw_base(row, tool, registry) if multi else covered)
                arms[tool] = {"status": "success", "metrics": metrics}
            data["rows"].append({"id": alias, "arms": arms})
    return Panel.parse(data)


def _refs():
    rows = subprocess.check_output(
        ["git", "ls-remote", REMOTE, "refs/heads/main", branch_data.REF], text=True)
    refs = dict((ref, sha) for sha, ref in (line.split() for line in rows.splitlines()))
    require(set(refs) == {"refs/heads/main", branch_data.REF}
            and all(SHA40.fullmatch(sha) for sha in refs.values()),
            "canonical refs unavailable")
    return refs


def load_bundle(root, refs, version, panel):
    """Read a single ordinary JSON file with source-bound evidence records.

    Agents cooperate honestly. Evidence references make results reproducible;
    no separate signature, keyring, artifact envelope or receipt store is needed.
    """
    from benchmarks.workplan import FACTS
    doc = read_json((Path(root) / "current.json").read_bytes())
    require(isinstance(doc, dict), "work evidence must be a JSON object")
    require(doc.get("schema") == SCHEMA, "incompatible work evidence schema")
    binding = {"snapshot": refs[branch_data.REF],
               "source": version["source_commit"], "identity": version["identity"]}
    mismatched = [key for key, value in binding.items() if doc.get(key) != value]
    require(not mismatched, "stale work evidence binding: " + ", ".join(mismatched))
    records = doc.get("records")
    require(isinstance(records, list), "expected evidence records")
    facts, resolutions, noise, supplemental = set(), {}, {}, {}
    baseline_tag = None
    rows = {r.id: r for r in panel.rows}
    outstanding = dict(obligations(panel))
    for artifact in records:
        require(isinstance(artifact, dict) and isinstance(artifact.get("evidence"), str)
                and artifact["evidence"].strip(), "missing evidence reference")
        kind = artifact.get("kind")
        # Replayed reports must remain locatable from any agent's checkout.
        if kind in ("metric", "resolution", "resolution_batch"):
            require(Path(artifact["evidence"]).is_absolute(),
                    "replayable evidence report path must be absolute")
        if kind == "fact":
            name = artifact.get("name")
            require(name in FACTS and name not in facts and artifact.get("verified") is True,
                    "invalid or duplicate evidence fact")
            facts.add(name)
        elif kind == "resolution":
            sample, tool, metric = (artifact.get(k) for k in ("sample", "tool", "metric"))
            key = (sample, tool, metric)
            reason = artifact.get("reason")
            require(sample in rows and tool in ROSTER and
                    (metric == "execution" or metric in METRIC_KEYS)
                    and reason in RESOLUTION_REASONS and key not in resolutions,
                    "invalid evidence resolution")
            resolutions[key] = reason
        elif kind == "resolution_batch":
            metric, reason = artifact.get("metric"), artifact.get("reason")
            members = artifact.get("members")
            require(metric in METRIC_KEYS and reason in ("historical_unrecoverable", "not_applicable")
                    and isinstance(members, list) and bool(members),
                    "invalid batch resolution")
            for member in members:
                require(isinstance(member, dict) and set(member) == {"sample", "tool"},
                        "invalid exact batch member")
                key = (member.get("sample"), member.get("tool"), metric)
                require(key in outstanding and outstanding[key] == "missing"
                        and key not in resolutions,
                        "batch member is not an unresolved missing metric")
                resolutions[key] = reason
        elif kind == "metric":
            sample, tool, metric = (artifact.get(k) for k in ("sample", "tool", "metric"))
            key = (sample, tool, metric)
            value = rational(artifact["value"])
            require(sample in rows and tool in ROSTER and metric in METRIC_KEYS
                    and rows[sample].success(tool) and key not in supplemental
                    and (rows[sample].value(metric, tool) is None
                         or rows[sample].value(metric, tool) == value),
                    "supplemental metric conflicts with published observation")
            supplemental[key] = value
        elif kind == "tag_baseline":
            require(baseline_tag is None and isinstance(artifact.get("tag"), str),
                    "invalid or duplicate tag baseline")
            baseline_tag = artifact["tag"]
        elif kind == "repeat_noise":
            axis, sample = artifact.get("axis"), artifact.get("sample")
            span = rational(artifact["span"])
            require(axis in ("ram", "instructions") and sample in rows and span >= 0
                    and sample not in noise.get(axis, {}),
                    "invalid repeat noise record")
            noise.setdefault(axis, {})[sample] = span
        else:
            raise ValueError("unsupported work evidence artifact")
    # Re-validate all numeric domains after adding only missing metrics.
    if supplemental:
        data = {"physical": [], "synthetic": [], "rows": []}
        for row in panel.rows:
            data[row.scope.value].append(row.id)
            arms = {tool: {"status": arm["status"], "metrics": dict(arm["metrics"])}
                    for tool, arm in row.arms.items()}
            for (sample, tool, metric), value in supplemental.items():
                if sample == row.id:
                    arms[tool]["metrics"][metric] = value
            data["rows"].append({"id": row.id, "arms": arms})
        panel = Panel.parse(data)
    return facts, resolutions, noise, panel, baseline_tag


def latest_tag():
    """The latest annotated semantic version tag, not a Git date guess."""
    lines = subprocess.check_output(["git", "ls-remote", "--tags", REMOTE], text=True)
    pattern = re.compile(r"refs/tags/(v(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?)\^\{\}\Z")
    order = {"alpha": 0, "beta": 1, "rc": 2, None: 3}
    choices = []
    for line in lines.splitlines():
        _, ref = line.split()
        match = pattern.fullmatch(ref)
        if match:
            tag, major, minor, patch, stage, number = match.groups()
            choices.append(((int(major), int(minor), int(patch), order[stage],
                             int(number or 0)), tag))
    return max(choices)[1] if choices else None


def _tag_binding(tag):
    require(isinstance(tag, str) and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.]+)?", tag),
            "invalid performance tag")
    ref = "refs/tags/" + tag
    lines = subprocess.check_output(["git", "ls-remote", REMOTE, ref, ref + "^{}"],
                                    text=True).splitlines()
    refs = dict((name, sha) for sha, name in (line.split() for line in lines))
    require(ref in refs and ref + "^{}" in refs, "annotated performance tag required")
    # Read only the exact annotated tag, require the same pinned signer as
    # the benchmark publisher, and reject a tag changing during the query.
    with tempfile.TemporaryDirectory(prefix="ivanka-work-tag-") as directory:
        git = lambda *args: subprocess.check_output(["git", "-C", directory, *args])
        git("init", "--bare", "--quiet")
        # Fetch an explicit local tag ref: FETCH_HEAD may be peeled by Git.
        git("fetch", "--quiet", "--depth=1", "--no-tags", REMOTE,
            ref + ":" + ref)
        fetched = git("rev-parse", ref).decode().strip()
        require(fetched == refs[ref], "tag changed during fetch")
        proc = subprocess.run(["git", "-C", directory, "verify-tag", "--raw", fetched],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        require(any(line.split()[2:3] == [branch_data.SIGNER.encode()]
                    for line in proc.stderr.splitlines()
                    if line.startswith(b"[GNUPG:] VALIDSIG ")), "unexpected tag signer")
        source = git("rev-parse", fetched + "^{}").decode().strip()
        require(source == refs[ref + "^{}"], "tag source binding differs")
        # Signed tag messages can explicitly bind an earlier measured source
        # and integrated image to a documentation-inclusive checkpoint.
        message = git("cat-file", "tag", fetched).decode().split("\n\n", 1)[1]
        measured = re.findall(r"^Exact measured assembler source: ([0-9a-f]{40})$",
                              message, re.M)
        images = re.findall(r"^Frozen-MiCall image: ([0-9a-f]{64})$", message, re.M)
        if measured or images:
            require(len(measured) == len(images) == 1, "ambiguous signed tag measurement binding")
            if measured[0] != source:
                git("fetch", "--quiet", "--depth=1", "--no-tags", REMOTE, measured[0])
                paths = ("src", "Cargo.toml", "Cargo.lock", "build.rs", "source_lints", "tests")
                left = git("ls-tree", source, "--", *paths)
                right = git("ls-tree", measured[0], "--", *paths)
                require(left == right and len(left.splitlines()) == len(paths),
                        "signed tag and measured source build trees differ")
            return {"tag": tag, "target": source, "source": measured[0], "identity": images[0],
                    "binding": "signed_tag_exact_measurement_and_equal_build_trees"}
        return {"tag": tag, "target": source, "source": source, "identity": None,
                "binding": "signed_tag_direct_source"}


def baseline_from_snapshot(report, evidence, tag, *, binding=None, cohort=None):
    """Use a verified tag's exact measurement binding, not guessed ancestry."""
    binding = binding or _tag_binding(tag)
    versions = [v for v in integrated_versions(evidence)
                if v["source_commit"] == binding["source"]
                and (binding["identity"] is None or v["identity"] == binding["identity"])]
    require(len(versions) == 1, "tag has no unique integrated measured image")
    version = versions[0]
    adopted = {"cohort": cohort} if cohort else {}
    return TaggedVersion(tag, version["source_commit"],
                         panel_from_snapshot(report, evidence, version, **adopted),
                         version["identity"])


def baseline_with_common_rivals(baseline, observed):
    """Apply only the common original-rival observations to the tag panel.

    Both base panels came from the same signed snapshot. A valid private
    bundle adds metrics, not new rival attempts or changed signed values.
    Retain the exact tagged candidate's observations, never the current
    candidate's measurements.
    """
    from benchmarks.qualification_dsl import CANDIDATE, RIVALS
    previous = {r.id: r for r in baseline.panel.rows}
    current = {r.id: r for r in observed.rows}
    require({k: r.scope for k, r in previous.items()} ==
            {k: r.scope for k, r in current.items()}, "tag manifest differs")
    data = {"physical": [], "synthetic": [], "rows": []}
    for old in baseline.panel.rows:
        row = current[old.id]
        arms = {}
        if CANDIDATE in old.arms:
            arms[CANDIDATE] = old.arms[CANDIDATE]
        for rival in RIVALS:
            before, after = old.arms.get(rival), row.arms.get(rival)
            require((before is None) == (after is None), "tag rival roster differs")
            if before is not None:
                require(before["status"] == after["status"]
                        and all(after["metrics"].get(k) == v
                                for k, v in before["metrics"].items()),
                        "tag rival observation changed")
                arms[rival] = after
        data[old.scope.value].append(old.id)
        data["rows"].append({"id": old.id, "arms": arms})
    return TaggedVersion(baseline.tag, baseline.source, Panel.parse(data), baseline.identity)


def reliability_minimum_witnesses(row, proofs, images):
    """Explain the existing published minimum, without recomputing its gate."""
    from benchmarks.qualification_dsl import RIVALS
    from benchmarks.weighted_alignment import validate_evidence

    if row.weight is None:
        return []
    minimum = 1 - row.weight
    witnesses = []
    for tool in RIVALS:
        if row.value("unmapped_to_covered_fraction", tool) != minimum:
            continue
        proof = proofs.get(tool)
        result = {"tool": tool, "status": "unavailable"}
        if proof is not None:
            try:
                require(images.get(tool) is not None, "missing rival image")
                value = validate_evidence(proof, image=images[tool])
                require(rational(value) == minimum, "published weight differs from proof")
                raw = rational(proof["unmapped_reads"]) / proof["raw_reads"]
                total = proof["total_q15_depth"]
                low = rational(proof["low_q15_depth"]) / total if total else rational(1)
                additional = (1 - raw) * low
                result.update(status="measured",
                              raw_unmapped_exact=str(raw),
                              low_depth_fraction_exact=str(low),
                              additional_low_depth_loss_exact=str(additional),
                              total_loss_exact=str(raw + additional))
            except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
                result["reason"] = str(exc)
        witnesses.append(result)
    return witnesses


def synthetic_reliability_audit(panel, families, *, signed_run=None):
    """Audit every expected original synthetic case without changing admission.

    Unknown reliability is not a low weight. Distinguish the absence of a
    successful rival from missing evidence for a successful rival. Preserve
    exact decimal threshold semantics used by the qualification algebra.
    """
    from collections import Counter, defaultdict
    from benchmarks.qualification_dsl import RIVALS

    threshold = rational("0.9")
    records = []
    counts = defaultdict(Counter)
    signed_rows = {r["alias"]: r for r in signed_run["samples"]} if signed_run else {}
    images = signed_run.get("images", {}) if signed_run else {}
    for row in panel.select(Synthetic):
        family = families.get(row.id, "unknown")
        successful = [tool for tool in RIVALS if row.success(tool)]
        missing = [tool for tool in successful
                   if row.value("unmapped_to_covered_fraction", tool) is None]
        weight = row.weight
        if not successful:
            status = "no_successful_rival"
        elif missing:
            status = "missing_rival_weight"
        elif weight > threshold:
            status = "above_threshold"
        else:
            status = "below_or_equal_threshold"
        counts[family][status] += 1
        record = {"sample": row.id, "family": family, "status": status,
                  "weight_exact": str(weight) if weight is not None else None,
                  "successful_rivals": successful,
                  "missing_rival_weights": missing}
        if signed_run is not None:
            proofs = signed_rows.get(row.id, {}).get("unmapped_to_covered_evidence", {})
            record["minimum_witnesses"] = reliability_minimum_witnesses(row, proofs, images)
        records.append(record)
    below = [r["sample"] for r in records if r["status"] == "below_or_equal_threshold"]
    unknown = [r["sample"] for r in records if r["weight_exact"] is None]
    measured = len(records) - len(unknown)
    return {
        "threshold": "0.9", "comparison": "strictly_greater",
        "measured": measured, "expected": len(records),
        "above_0_9": measured - len(below),
        "below_or_equal_0_9": below,
        "unknown": unknown,
        "by_family": {family: dict(sorted(c.items())) for family, c in sorted(counts.items())},
        "records": records,
        "all_weights_measured": bool(records) and not unknown,
        "admission_changed": False,
    }


def live_context(*, root=None, identity=None, tag=None, repository=None):
    """Read current live refs and the trusted snapshot; never write Git state."""
    from benchmarks.workplan import Context
    root = Path(root or os.environ.get("IVANKA_WORK_EVIDENCE", DEFAULT_ROOT))
    refs = _refs()
    sha = refs[branch_data.REF]
    if repository is None:
        with tempfile.TemporaryDirectory(prefix="ivanka-work-snapshot-") as folder:
            branch = branch_data.Branch(folder)
            frame = branch.read(sha)
    else:
        frame = branch_data.read_local_commit(Path(repository).resolve(), sha)
    assets = branch_data.unpack(frame)
    report = read_json(assets["runs.json"])
    evidence = read_json(assets["assembler-evidence.json"])
    facts, resolutions, noise = set(), {}, {}
    errors = []
    baseline, tag_binding = None, None
    cohort = None
    try:
        cohort = read_cohort(root, report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        errors.append("synthetic cohort: " + str(exc))
    if tag is None:
        try:
            tag = latest_tag()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            errors.append("tag discovery: " + str(exc))
    if tag is not None:
        try:
            tag_binding = _tag_binding(tag)
            baseline = baseline_from_snapshot(report, evidence, tag, binding=tag_binding,
                                              cohort=cohort)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            errors.append("performance tag baseline: " + str(exc))
    campaign = None
    try:
        campaign = read_campaign(root, report, evidence)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append("shared campaign: " + str(exc))
    version, panel, selection = qualification_selection(
        report, evidence, identity=identity, campaign=campaign,
        anchor_identity=baseline.identity if baseline else None, cohort=cohort)
    repeat_spans = ram_repeat_spans(version)
    if baseline is not None:
        tagged_image = next(v for v in integrated_versions(evidence)
                            if v["identity"] == baseline.identity)
        for sample, span in ram_repeat_spans(tagged_image).items():
            repeat_spans[sample] = max(span, repeat_spans.get(sample, 0))
    # Manifest identities are derived from the verified signed snapshot, not
    # accepted from CLI assertions. Cohort admission is a distinct proof.
    facts.add("canonical_manifest_verified")
    if cohort is not None:
        # Intent 024: a completely witnessed, signed-manifest-bound cohort
        # selection is the synthetic admission proof.
        facts.add("synthetic_admitted")
    px = published_px_progress(report)
    if px["complete"]:
        facts.add("px_and_remap_complete")
    if (root / "current.json").exists():
        try:
            verified, resolutions, noise, panel, recorded_tag = load_bundle(root, refs, version, panel)
            facts.update(verified)
            if recorded_tag is not None and recorded_tag != tag:
                errors.append("recorded tag differs from requested/latest tag; reconcile explicitly")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append("work evidence: " + str(exc))
    else:
        errors.append("private work evidence records unavailable")
    if baseline is not None:
        try:
            baseline = baseline_with_common_rivals(baseline, panel)
        except (ValueError, KeyError, TypeError) as exc:
            errors.append("performance tag common rivals: " + str(exc))
    synthetic_run = manifest(report)["synthetic"]
    families = {row["alias"]: row.get("family", "unknown")
                for row in synthetic_run["samples"]}
    reliability = synthetic_reliability_audit(panel, families, signed_run=synthetic_run)
    if reliability["all_weights_measured"]:
        facts.add("synthetic_reliability_audited")
    if tag is None:
        errors.append("verified performance tag baseline not selected")
    tag_evidence = {"tag": tag, "binding": tag_binding,
                    "ready": baseline is not None,
                    "scope": (profile({"identity": baseline.identity, "source_commit": baseline.source},
                                      baseline.panel)["scopes"] if baseline else None)}
    # Preserve known variability even when only a subset of pairs has repeats.
    for sample, span in repeat_spans.items():
        if sample in {r.id for r in panel.rows}:
            noise.setdefault("ram", {})[sample] = max(
                span, noise.get("ram", {}).get(sample, 0))
    require(_refs() == refs, "canonical refs advanced during query; retry")
    selection["manifest"] = campaign_manifest(report)
    return Context(panel, frozenset(facts), version["source_commit"], baseline,
                   resolutions, noise, selection, tag_evidence), {
        "snapshot": sha, "main_head": refs["refs/heads/main"],
        "source": version["source_commit"], "identity": version["identity"],
        "verified_facts": sorted(facts), "errors": errors,
        "performance_tag": tag, "tag_evidence": tag_evidence, "candidate_selection": selection,
        "observed_candidate_ram_repeat_spans": len(repeat_spans),
        "published_px_progress": px, "synthetic_reliability": reliability,
        "synthetic_cohort": (None if cohort is None else
                             {"replaced": len(cohort), "rule": "intent 024"}),
        "qualification_claim": False,
    }
