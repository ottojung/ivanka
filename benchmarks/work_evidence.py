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


def ram_repeat_spans(version):
    """Observed same-image/input replicate ranges, not assumed noise."""
    groups = {}
    for case in version.get("cases", []) + version.get("other_attempts", []):
        if case.get("outcome") != "success" or case.get("input_variant"):
            continue
        peak = _public_metrics(case.get("diagnostics", {})).get("peak_ram")
        if peak is None:
            continue
        key = (case["canonical_alias"], case["input_sha256"])
        measurements = groups.setdefault(key, {})
        pin = case["evidence_sha256"]
        require(pin not in measurements or measurements[pin] == peak,
                "same repeat receipt changed its RAM measurement")
        measurements[pin] = peak
    spans = {}
    for (sample, _), measurements in groups.items():
        if len(measurements) >= 2:
            span = max(measurements.values()) - min(measurements.values())
            spans[sample] = max(span, spans.get(sample, 0))
    return spans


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


# Founder decision, 2026-12-12 UTC (see AGENTS.md "Counted later attempt"):
# for the listed version and sample only, a later complete success with the
# same image and the same input replaces the preferred failed attempt.  Every
# pin must match exactly; any drift fails closed instead of guessing.
COUNTED_ATTEMPTS = {
    ("66d6acfbdd11e6a6b3e4a02cc147f39d7a896fb9f43a21b69680d4c988d78bdd", "real", "R128"): {
        "replaced_evidence_sha256": "81dc6c20b95fb73de8c80dbba04d20e8597ebf54f2e3333b002908bd5043b708",
        "counted_evidence_sha256": "cf1625bfd8f24e24010be19f770f85483187272a12cb08d9752167cc9d0bf44f",
        "input_sha256": "52a3f85f177c8031480812b785e58775374994ea9409fef66052f235cc2462b3",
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
                and current.get("outcome") == "failure"
                and current.get("input_sha256") == pins["input_sha256"],
                f"counted attempt {alias}: preferred case changed")
        later = [a for a in version.get("other_attempts", [])
                 if a.get("evidence_sha256") == pins["counted_evidence_sha256"]]
        require(len(later) == 1, f"counted attempt {alias}: later attempt missing")
        later = later[0]
        require(later.get("cohort") == cohort and later.get("canonical_alias") == alias
                and later.get("outcome") == "success" and not later.get("input_variant")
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
        for c in v.get("cases", []):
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
