"""Stateless, cumulative private Ivanka work graph on the current evidence.

No saved achievements, no scheduler, and no authority to run benchmark jobs.
Checks describe current obligations; agents investigate manual nodes every query.
"""
from dataclasses import dataclass
import hashlib
import json
from typing import Callable

from benchmarks.qualification_dsl import (
    Advantage, All, CANDIDATE, Complete, Dominate, Efficiency, Floor, Panel,
    Pass, Physical, Q, RIVALS, Synthetic,
)
from benchmarks.qualifications import (
    Alignment, CATALOGUE, PhysicalAlign, RAM,
)


@dataclass(frozen=True)
class Context:
    panel: Panel
    # Facts must refer to this exact current candidate and evidence snapshot.
    # An absent/unverified fact is false; the CLI itself cannot authenticate.
    facts: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Node:
    name: str
    check: Callable[[Context], dict]
    description: str
    depends_on: tuple[str, ...] = ()


def result(done, **details):
    return {"done": bool(done), **details}


def AlwaysWork(_context):
    """Obviously unsatisfiable: a standing duty, not a historical achievement."""
    return result(False, standing_duty=True)


def Fact(name):
    return lambda context: result(name in context.facts, fact=name)


def Qualifications(*names, complete=False):
    def check(context):
        reports = {name: CATALOGUE[name].evaluate(context.panel) for name in names}
        return result(all(Pass(r) and (not complete or Complete(r))
                          for r in reports.values()), qualifications=reports)
    return check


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


def DiagnosticPanel(context):
    """Fixed comparator-derived pair mask, independent of candidate success.

    A candidate may not improve its selectable objective by losing a required
    pair. Other available rival observations also set each normalization range.
    """
    expected, missing, evidence = {}, {}, []
    for row in sorted(context.panel.rows, key=lambda r: r.id):
        evidence.append({
            "sample": row.id, "scope": row.scope.value, "weight": str(row.weight),
            "rivals": {a: {k: str(row.value(k, a)) for k in DIAGNOSTICS}
                       for a in RIVALS},
        })
        rivals = [a for a in RIVALS
                  if all(row.value(k, a) is not None for k in DIAGNOSTICS)]
        if not rivals or row.weight is None:
            continue
        expected[row.id] = rivals
        absent = [k for k in DIAGNOSTICS if row.value(k, CANDIDATE) is None]
        if absent:
            missing[row.id] = absent
    report = CATALOGUE["QMET!"].evaluate(context.panel)
    mask_matches = report["pair_mask"] == expected
    panel_hash = hashlib.sha256(json.dumps(evidence, sort_keys=True,
                                           separators=(",", ":")).encode()).hexdigest()
    return result(not missing and mask_matches, expected_pair_mask=expected,
                  comparator_panel_sha256=panel_hash, missing_candidate_metrics=missing,
                  objective_selectable=bool(expected) and not missing and mask_matches,
                  objective=report)


def Legacy(scope):
    """Requested historical P0/P1 milestone, not a new-spec certificate."""
    alignment = PhysicalAlign if scope is Physical else Alignment
    checks = [Dominate(Advantage(alignment), over=scope),
              Floor("0.70", "20/21", Efficiency(RAM), over=scope),
              Dominate(Advantage(RAM), over=scope)]
    if scope is Synthetic:
        checks.append(Floor("0.90", "0", Alignment, over=scope))
    qualification = Q(*checks)

    def check(context):
        report = qualification.evaluate(context.panel)
        return result(Pass(report), numerical=report)
    return check


NODES = (
    Node("PX", Fact("px_and_remap_complete"),
         "Run ordinary PX and remap benchmarks until all expected arms have authenticated terminal evidence; preserve failures and publication."),
    Node("Infrastructure", AlwaysWork,
         "Inspect storage, guard/worker liveness, failures and actual throughput; repair concrete problems."),
    Node("Publication", AlwaysWork,
         "Check signed version publication and verified terminal receipt progress; recover stalls."),
    Node("EvidenceCollection", AlwaysWork,
         "Collect new metrics prospectively, backfill retained artifacts and audit missingness without unauthorized reruns."),
    Node("Manifest", Fact("canonical_manifest_verified"),
         "Verify the current candidate's expected physical/synthetic sample identities and cohort revision."),
    Node("DevelopmentReview", AlwaysWork,
         "Review measured candidate improvements, promote the best coherent source, and maintain focused tests and code quality."),
    Node("EvidenceAdapter", Fact("authenticated_adapter_ready"),
         "Integrate and validate the signed-snapshot panel adapter and certificate verification."),
    Node("Admission", Fact("synthetic_admitted"),
         "Establish all 464 synthetic admission witnesses; audit W>0.9 separately."),
    Node("ReliabilityAudit", Fact("synthetic_reliability_audited"),
         "Audit synthetic W>0.9; report violations without silently changing the cohort."),
    Node("DiagnosticValidation", Fact("diagnostic_variants_validated"),
         "Calibrate and pin the six uncovered diagnostic variants on known-truth controls."),
    Node("P0", AllOf(CandidateRuns(Physical),
                     CandidateMetrics(Physical, "covered_alignment"),
                     CandidateMetrics(Physical, "peak_ram", full_rival_row=True),
                     Legacy(Physical)),
         "Achieve the scoped physical numerical baseline."),
    Node("P1", AllOf(CandidateRuns(Synthetic),
                     CandidateMetrics(Synthetic, "hybrid_alignment"),
                     CandidateMetrics(Synthetic, "peak_ram", full_rival_row=True),
                     Legacy(Synthetic)),
         "Achieve the scoped synthetic numerical baseline; admission work proceeds independently."),
    Node("Tag", Fact("current_joint_p0_p1_tag_verified"),
         "Verify and tag one coherent P0/P1 integrated source under the exact legacy gate.",
         ("P0", "P1", "Admission", "Manifest")),
    Node("P2", Qualifications("QA0", "QA+", "QR0", "QR+"),
         "Achieve the stronger alignment and RAM catalogue.", ("P0", "P1", "Admission", "Manifest")),
    Node("P3", AllOf(CandidateMetrics(All, "retired_instructions", full_rival_row=True),
                     Qualifications("QT0", "QT+")),
         "Improve absolute instruction-count efficiency whenever comparable evidence exists.", ("P2",)),
    Node("P4", AllOf(DiagnosticPanel, Qualifications("QMET+")),
         "Achieve broad weighted diagnostic superiority.", ("P2", "DiagnosticValidation")),
    Node("P5", Qualifications("QA0", "QA+", "QR0", "QR+", "QT0", "QT+", "QMET+",
                              complete=True),
         "Complete independently authenticated evidence; recover absent rival data and measurements.",
         ("P3", "P4", "EvidenceAdapter", "ReliabilityAudit")),
    Node("QMET!", AllOf(DiagnosticPanel, AlwaysWork),
         "Improve the objective only on identical comparator panels; preserve all attained current checks.",
         ("P4",)),
    Node("Release", Fact("current_full_certificate_verified"),
         "Verify full release certificate and deployment readiness.", ("P5", "Tag")),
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
            for dep in self.nodes[name].depends_on:
                visit(dep)
            visiting.remove(name)
            visited.add(name)

        for name in self.nodes:
            visit(name)

    def query(self, context):
        states = {}

        def visit(name):
            if name in states:
                return states[name]
            node = self.nodes[name]
            parents = {dep: visit(dep) for dep in node.depends_on}
            local = node.check(context)
            blocked = [dep for dep, state in parents.items() if not state["done"]]
            done = local["done"] and not blocked
            ancestors = {ancestor for dep, parent in parents.items()
                         for ancestor in (*parent["ancestors"], dep)}
            state = {"done": done, "ready": not done and not blocked,
                     "ancestors": sorted(ancestors),
                     "blocked_by": blocked, "depends_on": list(node.depends_on),
                     "description": node.description, "check": local}
            states[name] = state
            return state

        for name in self.nodes:
            visit(name)
        return {"ready": [name for name, s in states.items() if s["ready"]],
                "blocked": [name for name, s in states.items() if s["blocked_by"]],
                "completed": [name for name, s in states.items() if s["done"]],
                "nodes": states}


GRAPH = WorkGraph(NODES)

FACTS = (
    "px_and_remap_complete", "canonical_manifest_verified",
    "authenticated_adapter_ready", "synthetic_admitted",
    "synthetic_reliability_audited", "diagnostic_variants_validated",
    "current_joint_p0_p1_tag_verified", "current_full_certificate_verified",
)
