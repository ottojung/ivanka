"""Stateless, cumulative private Ivanka work graph on the current evidence.

No saved achievements, no scheduler, and no authority to run benchmark jobs.
Checks describe current obligations; agents investigate manual nodes every query.
"""
from dataclasses import dataclass, field
import hashlib
import json
from typing import Callable

from benchmarks.qualification_dsl import (
    All, CANDIDATE, EvidenceSummary, Panel, Pass, Physical, Q, RIVALS, Synthetic,
)
from benchmarks.performance_tag import TaggedVersion, check_performance_tag
from benchmarks.evidence_resolution import resolve
from benchmarks.qualifications import (
    CATALOGUE, MaybeNormalizedAlignment, QA_PHYSICAL, QA_SYNTHETIC,
)


@dataclass(frozen=True)
class Context:
    panel: Panel
    # Facts must refer to this exact current candidate and evidence snapshot.
    # An absent fact is false; retain the measurement or check that supports it.
    facts: frozenset[str] = frozenset()
    source: str | None = None
    tag_baseline: TaggedVersion | None = None
    resolutions: dict = field(default_factory=dict)
    repeat_noise: dict = field(default_factory=dict)
    candidate_selection: dict = field(default_factory=dict)
    tag_evidence: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Node:
    name: str
    check: Callable[[Context], dict]
    description: str
    depends_on: tuple[str, ...] = ()
    work_requires: tuple[str, ...] = ()


def result(done, **details):
    return {"done": bool(done), **details}


def AlwaysWork(_context):
    """Obviously unsatisfiable: a standing duty, not a historical achievement."""
    return result(False, standing_duty=True)


def Fact(name):
    return lambda context: result(name in context.facts, fact=name)


def Qualifications(*names):
    def check(context):
        reports = {name: CATALOGUE[name].evaluate(context.panel) for name in names}
        return result(all(Pass(r) for r in reports.values()), qualifications=reports,
                      evidence={name: EvidenceSummary(r) for name, r in reports.items()})
    return check


def EvidenceComplete(context):
    """Resolve evidence obligations independently of numerical comparison."""
    return resolve(context.panel, context.resolutions,
                   defer_candidate_execution=context.candidate_selection.get("target_provisional", False))


def EvidenceCollection(context):
    report = EvidenceComplete(context)
    return result(False, standing_duty=True, pending=report["pending"],
                  pending_count=report["pending_count"], pending_groups=report["pending_groups"],
                  resolved=report["resolved"])


def _summaries(local):
    """Expose numerical evidence even on completed or blocked milestones."""
    found = list(local.get("evidence", {}).values())
    for child in local.get("checks", []):
        found.extend(_summaries(child))
    return found


def AllOf(*checks):
    def check(context):
        parts = [c(context) for c in checks]
        return result(all(p["done"] for p in parts), checks=parts)
    return check


def CandidateRuns(scope):
    """No omitted attempt, no candidate failure against a successful rival."""
    def check(context):
        rows = context.panel.select(scope)
        missing = [r.id for r in rows
                   if r.arms.get(CANDIDATE, {}).get("status") not in ("success", "failed")]
        failed = [r.id for r in rows if r.candidate_failed]
        return result(bool(rows) and not missing and not failed,
                      missing_attempts=missing, candidate_failures=failed)
    return check


def CandidateMetrics(scope, *metrics, full_rival_row=False):
    """Require candidate values wherever relevant rival values already exist.

    No obligation is manufactured from missing rival data. This is separate
    from the numeric predicate; it cannot turn absent data into a loss.
    """
    def check(context):
        missing = {}
        for row in context.panel.select(scope):
            for key in metrics:
                present = [row.value(key, a) is not None for a in RIVALS]
                relevant = all(present) if full_rival_row else any(present)
                if relevant and row.value(key, CANDIDATE) is None:
                    missing.setdefault(row.id, []).append(key)
        return result(not missing, missing_candidate_metrics=missing)
    return check


DIAGNOSTICS = ("exact_coverage", "likelihood", "continuity",
               "kmer_precision", "kmer_recall", "soft_clip_count")
# The QMET advantages (founder decision 2026-12-18: kmer_precision is
# reported but not scored). The pair mask follows the scored metrics.
# maybe_normalized_alignment_score is scored too (founder decision
# 2026-12-18T06:20:23Z); it is derived from hybrid alignment, never stored.
SCORED_DIAGNOSTICS = tuple(k for k in DIAGNOSTICS if k != "kmer_precision") + (
    MaybeNormalizedAlignment.name,)


def scored_value(row, key, tool):
    if key == MaybeNormalizedAlignment.name:
        return MaybeNormalizedAlignment.get(row, tool)
    return row.value(key, tool)


def DiagnosticPanel(context, *, extra=False):
    """Fixed comparator-derived pair mask, independent of candidate success.

    A candidate may not improve its selectable objective by losing a required
    pair. Other available rival observations also set each normalization range.
    """
    keys = SCORED_DIAGNOSTICS + ("retired_instructions", "peak_ram") if extra else SCORED_DIAGNOSTICS
    expected, missing, evidence = {}, {}, []
    for row in sorted(context.panel.rows, key=lambda r: r.id):
        evidence.append({
            "sample": row.id, "scope": row.scope.value, "weight": str(row.weight),
            "rivals": {a: {k: str(scored_value(row, k, a)) for k in keys}
                       for a in RIVALS},
        })
        rivals = [a for a in RIVALS
                  if all(scored_value(row, k, a) is not None for k in keys)]
        if not rivals or row.weight is None:
            continue
        expected[row.id] = rivals
        absent = [k for k in keys if scored_value(row, k, CANDIDATE) is None]
        if absent:
            missing[row.id] = absent
    from benchmarks.qualifications import MAG, MAG_EXTRA
    from benchmarks.qualification_dsl import Maximize
    report = Maximize(MAG_EXTRA if extra else MAG).evaluate(context.panel)
    mask_matches = report["pair_mask"] == expected
    panel_hash = hashlib.sha256(json.dumps(evidence, sort_keys=True,
                                           separators=(",", ":")).encode()).hexdigest()
    return result(not missing and mask_matches, expected_pair_mask=expected,
                  comparator_panel_sha256=panel_hash, missing_candidate_metrics=missing,
                  objective_selectable=bool(expected) and not missing and mask_matches,
                  objective=report)


def ExtraDiagnosticPanel(context):
    return DiagnosticPanel(context, extra=True)


def AlignmentDominance(scope):
    """Reuse the corresponding predicate from QA+, not a second gate."""
    if scope not in (Physical, Synthetic):
        raise ValueError("expected a physical or synthetic alignment scope")
    qualification = Q(QA_PHYSICAL if scope is Physical else QA_SYNTHETIC)

    def check(context):
        report = qualification.evaluate(context.panel)
        return result(Pass(report), qualification="QA+",
                      scope=scope.value, numerical=report,
                      evidence={"QA+:" + scope.value: EvidenceSummary(report)})
    return check


def DevelopmentReview(context):
    return result(False, standing_duty=True, candidate_selection=context.candidate_selection,
                  action="Compare measured challengers on matched evidence; select a coherent qualification target before committing scarce workers to a full campaign.")


def CandidateSelection(context):
    selection = context.candidate_selection
    return result(not selection.get("target_provisional", False),
                  candidate_selection=selection,
                  action="Agree on one coherent target and record it in shared campaign.json; do not launch a full campaign from an inspection or provisional anchor.")


def TagBaseline(context):
    return result(context.tag_baseline is not None,
                  tag_evidence=context.tag_evidence,
                  action="Reconcile signed tag measurement binding and published image; recover retained evidence before considering new runs.")


def PerformanceTag(context):
    selected = context.candidate_selection.get("selected") or {}
    return check_performance_tag(context.panel, context.source, context.tag_baseline,
                                 repeat_noise=context.repeat_noise,
                                 identity=selected.get("identity"))


BETA_RELEASE = "Beta Release"
PRODUCTION_RELEASE = "Production Release"

NODES = (
    Node("PX", Fact("px_and_remap_complete"),
         "Run ordinary PX and remap benchmarks until all expected arms have authenticated terminal evidence; preserve failures and publication."),
    Node("Infrastructure", AlwaysWork,
         "Inspect storage, guard/worker liveness, failures and actual throughput; repair concrete problems."),
    Node("Publication", AlwaysWork,
         "Check signed version publication and verified terminal receipt progress; recover stalls."),
    Node("EvidenceCollection", EvidenceCollection,
         "Collect new metrics prospectively, backfill retained artifacts and audit missingness without unauthorized reruns."),
    Node("Manifest", Fact("canonical_manifest_verified"),
         "Verify the current candidate's expected physical/synthetic sample identities and cohort revision."),
    Node("TagBaseline", TagBaseline,
         "Reconcile the latest signed tag with its exact measured source and integrated image; preserve historical scope."),
    Node("PerformanceTag", PerformanceTag,
         "Inspect measured performance against the latest verified performance tag; tag a coherent improved source when requested.",
         work_requires=("CandidateSelection",)),
    Node("CandidateSelection", CandidateSelection,
         "Resolve the coherent qualification target when no joint evaluated candidate exists; preserve the measured checkpoint and compare challengers."),
    Node("DevelopmentReview", DevelopmentReview,
         "Review measured candidate improvements, promote the best coherent source, and maintain focused tests and code quality."),
    Node("TagNoiseCalibration", Fact("tag_noise_calibrated"),
         "Calibrate tag-only resource noise envelopes from comparable same-source repeated measurements; do not launch unauthorized reruns."),
    Node("EvidenceAdapter", Fact("authenticated_adapter_ready"),
         "Maintain the snapshot adapter; record private evidence, recover missing stage metrics and verify release results."),
    Node("Admission", Fact("synthetic_admitted"),
         "Establish all 464 synthetic admission witnesses; audit W>0.9 separately."),
    Node("ReliabilityAudit", Fact("synthetic_reliability_audited"),
         "Audit synthetic W>0.9; report violations without silently changing the cohort."),
    Node("GeneralizationAudit", Fact("current_generalization_audit_verified"),
         "Evaluate a locked source on genuinely fresh, independently reserved inputs. Report transfer and uncertainty; do not use audit outcomes to select this generation's candidate."),
    Node("DiagnosticValidation", Fact("diagnostic_variants_validated"),
         "Calibrate and pin the six uncovered diagnostic variants on known-truth controls."),
    Node("P0", AllOf(CandidateRuns(Physical),
                     CandidateMetrics(Physical, "covered_alignment"),
                     AlignmentDominance(Physical)),
         "Achieve QA+ on physical samples.", work_requires=("CandidateSelection",)),
    Node("P1", AllOf(CandidateRuns(Synthetic),
                     CandidateMetrics(Synthetic, "hybrid_alignment"),
                     AlignmentDominance(Synthetic),
                     Qualifications("QA0")),
         "Achieve QA0 and QA+ on synthetic samples; admission work proceeds independently.",
         work_requires=("CandidateSelection",)),
    Node("P2", AllOf(CandidateMetrics(All, "peak_ram", full_rival_row=True),
                     Qualifications("QR0", "QR+")),
         "Achieve pooled RAM qualifications while inheriting QA0 and QA+.",
         ("P0", "P1", "Admission", "Manifest"), work_requires=("CandidateSelection",)),
    Node("P3", AllOf(CandidateMetrics(All, "retired_instructions", full_rival_row=True),
                     Qualifications("QT0", "QT+")),
         "Improve absolute instruction-count efficiency whenever comparable evidence exists.", ("P2",),
         work_requires=("CandidateSelection",)),
    Node("P4", AllOf(DiagnosticPanel, Qualifications("QMET+")),
         "Achieve weighted diagnostic magnitude superiority.", ("P2", "DiagnosticValidation"),
         work_requires=("CandidateSelection",)),
    Node("P5", EvidenceComplete,
         "Complete comparative evidence; recover absent rival data and measurements independently of numerical superiority.",
         ("PX",)),
    Node("QMET!", AllOf(ExtraDiagnosticPanel, AlwaysWork),
         "Improve the objective only on identical comparator panels; preserve all attained current checks.",
         ("P4",), work_requires=("CandidateSelection",)),
    Node(BETA_RELEASE, Fact("current_full_certificate_verified"),
         "Verify full release certificate and deployment readiness.",
         ("P3", "P4", "P5", "EvidenceAdapter", "ReliabilityAudit"),
         work_requires=("CandidateSelection",)),
    # Production track (Intent 027, founder decision 2026-12-21). One node per
    # milestone, in the recorded order; ProductionMilestones joins them.
    Node("OutputLocking", Fact("output_locking_complete"),
         "Intent 027 milestone 1: lock the assembler's output on a broad deterministic corpus so that any semantic change to its output breaks a test; do this before any refactoring."),
    Node("BlindTest", Fact("blind_test_ready"),
         "Intent 027 milestone 2 (in parallel): run the hidden samples with the open benchmark's own code on the host that holds them, publish only their numbers on the signed benchmark-hidden branch, and lock the scoring rule before the first blind run; the founder sets up the host and the secret FASTQs."),
    Node("RealisticCohort", Fact("realistic_cohort_complete"),
         "Intent 027 milestone 3: realistic reads and coverage (2x250 and 2x300 reads, indel errors, real contamination, within-patient diversity, HCV 1b to 6 and HLA-B, low depth)."),
    Node("ModelCore", Fact("model_core_complete"),
         "Intent 027 milestone 4: replace the count and ratio cutoffs with a graph or likelihood model, measured against the locked tests, the realistic cohort and the blind test.",
         ("OutputLocking", "BlindTest", "RealisticCohort")),
    Node("ComplexityBounds", Fact("complexity_bounds_complete"),
         "Intent 027 milestone 5: tight worst-case time and space bounds, written against the new core.",
         ("ModelCore",)),
    Node("ProductionMilestones", lambda _context: result(True, joins_milestones=True),
         "All production milestones of docs/intents/027-production-readiness.md are done.",
         ("OutputLocking", "BlindTest", "RealisticCohort", "ModelCore", "ComplexityBounds")),
    Node("ProductionIntegration", Fact("production_workplan_integrated"),
         "Properly integrate the results of the production milestones into benchmarks/workplan.py, replacing Intent 027's fact placeholders with checks on the new evidence.",
         ("ProductionMilestones",)),
    Node(PRODUCTION_RELEASE, Fact("production_release_verified"),
         "Ivanka replaces IVA in MiCall on real samples; checked as ProductionIntegration defines.",
         # Founder decision 2026-12-21T20:07:45Z ("Add it"): the beta
         # release must also stay done.
         ("ProductionIntegration", BETA_RELEASE)),
)


class WorkGraph:
    def __init__(self, nodes):
        self.nodes = {n.name: n for n in nodes}
        if len(self.nodes) != len(nodes):
            raise ValueError("duplicate node")
        visiting, visited = set(), set()

        def visit(name):
            if name in visiting:
                raise ValueError("cyclic work graph")
            if name in visited:
                return
            if name not in self.nodes:
                raise ValueError("unknown dependency: " + name)
            visiting.add(name)
            for dep in (*self.nodes[name].depends_on, *self.nodes[name].work_requires):
                visit(dep)
            visiting.remove(name)
            visited.add(name)

        for name in self.nodes:
            visit(name)

    def query(self, context=None):
        if context is None:
            from benchmarks.work_evidence import live_context
            context, _ = live_context()
        states = {}

        def visit(name):
            if name in states:
                return states[name]
            node = self.nodes[name]
            parents = {dep: visit(dep) for dep in node.depends_on}
            local = node.check(context)
            blocked = [dep for dep, state in parents.items() if not state["done"]]
            done = local["done"] and not blocked
            # Launch prerequisites govern only outstanding work, not the
            # truth of an already satisfied numerical/evidence predicate.
            launch_parents = {dep: visit(dep) for dep in node.work_requires}
            launch_blocked = [dep for dep, state in launch_parents.items()
                              if not state["done"]] if not done else []
            ancestors = {ancestor for dep, parent in parents.items()
                         for ancestor in (*parent["ancestors"], dep)}
            summaries = _summaries(local)
            state = {"done": done, "ready": not done and not blocked and not launch_blocked,
                     "work_requires": list(node.work_requires),
                     "launch_blocked_by": launch_blocked,
                     "numerical_evidence": summaries,
                     "vacuous": bool(summaries) and all(x["vacuous"] for x in summaries),
                     "contains_vacuous_checks": any(x["vacuous_checks"] for x in summaries),
                     "ancestors": sorted(ancestors),
                     "blocked_by": blocked, "depends_on": list(node.depends_on),
                     "description": node.description, "check": local}
            states[name] = state
            return state

        for name in self.nodes:
            visit(name)
        return {"ready": [name for name, s in states.items() if s["ready"]],
                "blocked": [name for name, s in states.items()
                            if s["blocked_by"] or s["launch_blocked_by"]],
                "completed": [name for name, s in states.items() if s["done"]],
                "nodes": states}


GRAPH = WorkGraph(NODES)

FACTS = (
    "px_and_remap_complete", "canonical_manifest_verified",
    "authenticated_adapter_ready", "synthetic_admitted",
    "synthetic_reliability_audited", "diagnostic_variants_validated",
    "current_full_certificate_verified", "tag_noise_calibrated",
    "current_generalization_audit_verified",
    "output_locking_complete", "blind_test_ready", "realistic_cohort_complete",
    "model_core_complete", "complexity_bounds_complete",
    "production_workplan_integrated",
    "production_release_verified",
)
