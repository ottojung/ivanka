"""Stateless work obligations are deliberately separate from qualifications."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from benchmarks import qualifications as q
from benchmarks.qualification_dsl import Complete, Pass, Physical, RIVALS
from benchmarks.test_qualification_dsl import complete_arms, panel, row
from benchmarks.workplan import (
    AlwaysWork, CandidateRuns, Context, DiagnosticPanel, FACTS, GRAPH, Node,
    WorkGraph, result,
)


def good_arms(**changes):
    return complete_arms(ivanka=dict(
        covered_alignment=1100, hybrid_alignment=1100, peak_ram=900,
        retired_instructions=900, exact_coverage="0.6", likelihood=10,
        continuity=250, kmer_precision="0.6", kmer_recall="0.6",
        soft_clip_count=10) | changes)


def good_panel():
    return panel(physical=("p",), synthetic=("s",),
                 rows=(row("p", good_arms()), row("s", good_arms())))


class WorkPlan(unittest.TestCase):
    def test_vacuous_pass_instructions_without_data(self):
        arms = good_arms()
        for arm in arms.values():
            del arm["metrics"]["retired_instructions"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", arms)))
        for qualification in (q.QT0, q.QT_PLUS):
            report = qualification.evaluate(p)
            self.assertTrue(Pass(report))
            self.assertFalse(Complete(report))
        graph = GRAPH.query(Context(p, frozenset(FACTS)))
        self.assertTrue(graph["nodes"]["P3"]["done"])
        self.assertTrue(graph["nodes"]["P3"]["vacuous"])
        self.assertFalse(graph["nodes"]["P5"]["done"])
        evidence = graph["nodes"]["EvidenceCollection"]["check"]
        self.assertTrue(any(r["metric"] == "retired_instructions" for r in evidence["pending"]))
        self.assertEqual(sum(g["count"] for g in evidence["pending_groups"]), evidence["pending_count"])
        self.assertTrue(any(g["metric"] == "retired_instructions" for g in evidence["pending_groups"]))

    def test_missing_candidate_can_pass_math_but_reopens_work(self):
        bad = good_arms(covered_alignment=0)
        del bad["ivanka"]
        p = panel(physical=("p", "bad"), synthetic=("s",),
                  rows=(row("p", good_arms()), row("bad", bad),
                        row("s", good_arms())))
        self.assertTrue(Pass(q.QA_PLUS.evaluate(p)))
        self.assertFalse(CandidateRuns(Physical)(Context(p))["done"])
        state = GRAPH.query(Context(p, frozenset(FACTS)))
        self.assertIn("P0", state["ready"])
        self.assertFalse(state["nodes"]["P2"]["done"])
        self.assertFalse(state["nodes"]["P3"]["done"])
        self.assertFalse(state["nodes"]["P4"]["done"])

    def test_failed_candidate_is_work_not_a_fabricated_metric(self):
        arms = good_arms()
        arms["ivanka"] = {"status": "failed"}
        p = panel(physical=("p",), rows=(row("p", arms),))
        self.assertTrue(Pass(q.QA_PLUS.evaluate(p)))
        self.assertEqual(CandidateRuns(Physical)(Context(p))["candidate_failures"], ["p"])

    def test_objective_withheld_bad_sample_not_selectable(self):
        good, bad = good_arms(), good_arms(exact_coverage="0.1", likelihood=50,
                                            continuity=1, kmer_precision="0.1",
                                            kmer_recall="0.1", soft_clip_count=100)
        baseline = panel(physical=("p", "bad"),
                         rows=(row("p", good), row("bad", bad)))
        initial = DiagnosticPanel(Context(baseline))
        self.assertTrue(initial["objective_selectable"])
        bad["ivanka"] = {"status": "failed"}
        hidden = panel(physical=("p", "bad"),
                       rows=(row("p", good), row("bad", bad)))
        later = DiagnosticPanel(Context(hidden))
        self.assertGreater(later["objective"]["value"], initial["objective"]["value"])
        self.assertFalse(later["objective_selectable"])
        self.assertFalse(later["done"])
        self.assertEqual(later["expected_pair_mask"], initial["expected_pair_mask"])
        self.assertEqual(later["comparator_panel_sha256"], initial["comparator_panel_sha256"])
        bad["iva"]["metrics"]["likelihood"] = 21
        changed = panel(physical=("p", "bad"), rows=(row("p", good), row("bad", bad)))
        self.assertNotEqual(DiagnosticPanel(Context(changed))["comparator_panel_sha256"],
                            initial["comparator_panel_sha256"])

    def test_partial_rival_diagnostics_usable(self):
        arms = good_arms()
        del arms["velvet"]
        del arms["abyss"]["metrics"]["likelihood"]
        p = panel(physical=("p",), rows=(row("p", arms),))
        report = q.QMET_PLUS.evaluate(p)
        self.assertTrue(Pass(report))
        self.assertFalse(Complete(report))
        self.assertTrue(DiagnosticPanel(Context(p))["objective_selectable"])
        objective = q.QMET_MAX.evaluate(p)
        self.assertEqual(objective["pair_mask"]["p"],
                         [a for a in RIVALS if a not in ("velvet", "abyss")])
        self.assertFalse(Complete(objective))

    def test_missing_candidate_counter_with_rival_data_reopens_p3(self):
        arms = good_arms()
        del arms["ivanka"]["metrics"]["retired_instructions"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", arms)))
        self.assertTrue(Pass(q.QT_PLUS.evaluate(p)))
        state = GRAPH.query(Context(p, frozenset(FACTS)))
        self.assertIn("P3", state["ready"])
        self.assertTrue(state["nodes"]["P2"]["done"])

    def test_stateless_regression_and_inheritance(self):
        facts = frozenset(FACTS)
        original = GRAPH.query(Context(good_panel(), facts))
        self.assertTrue(original["nodes"]["P5"]["done"])
        self.assertIn("P2", original["nodes"]["P3"]["ancestors"])
        self.assertIn("P2", original["nodes"]["P4"]["ancestors"])
        changed = panel(physical=("p",), synthetic=("s",),
                        rows=(row("p", good_arms()), row("s", good_arms(
                            hybrid_alignment=940))))
        later = GRAPH.query(Context(changed, facts))
        self.assertIn("P1", later["ready"])
        self.assertFalse(later["nodes"]["P3"]["done"])
        self.assertEqual(GRAPH.query(Context(good_panel(), facts)), original)

    def test_parallel_frontier_and_standing_duties(self):
        # Physical likelihood and soft clips stay good: they are part of the
        # physical quality share of the resource checks, so worse ones there
        # would also fail P2 (founder decision 2026-12-20). Instructions are
        # high enough to lose even against the rivals' quality-adjusted cost.
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", good_arms(retired_instructions=3000,
                                           exact_coverage="0.1", kmer_precision="0.1",
                                           kmer_recall="0.1", continuity=1)),
                        row("s", good_arms(retired_instructions=3000, likelihood=100,
                                           exact_coverage="0.1", kmer_precision="0.1",
                                           kmer_recall="0.1", continuity=1, soft_clip_count=100))))
        facts = frozenset(set(FACTS) - {"px_and_remap_complete"})
        state = GRAPH.query(Context(p, facts))
        for name in ("P3", "P4", "PX", "Infrastructure", "Publication",
                     "EvidenceCollection", "DevelopmentReview"):
            self.assertIn(name, state["ready"])
        self.assertFalse(state["nodes"]["P5"]["ready"])
        self.assertEqual(state["nodes"]["P5"]["blocked_by"], ["PX"])
        self.assertFalse(AlwaysWork(Context(p, facts))["done"])

    def test_p5_verified_terminal_resolution_not_omission(self):
        arms = good_arms()
        arms["abyss"] = {"status": "failed"}
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", good_arms())))
        facts = frozenset({"px_and_remap_complete"})
        self.assertFalse(GRAPH.query(Context(p, facts))["nodes"]["P5"]["done"])
        resolutions = {("p", "abyss", "execution"): "irreducible_assembler_failure"}
        resolved = GRAPH.query(Context(p, facts, resolutions=resolutions))
        self.assertTrue(resolved["nodes"]["P5"]["done"])
        del arms["abyss"]
        missing = panel(physical=("p",), synthetic=("s",),
                        rows=(row("p", arms), row("s", good_arms())))
        self.assertFalse(GRAPH.query(Context(missing, facts,
                                            resolutions=resolutions))["nodes"]["P5"]["done"])

    def test_p5_arm_with_no_counted_outcome_is_left_out_only_for_itself(self):
        # Intent 025 rule 5 (2026-12-29 "Only that assembler"): the arm is absent,
        # and only an infrastructure_unavailable record resolves it; a failed arm
        # cannot be resolved that way, nor an absent one as an assembler failure.
        arms = good_arms()
        del arms["velvet"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", good_arms())))
        facts = frozenset({"px_and_remap_complete"})
        self.assertFalse(GRAPH.query(Context(p, facts))["nodes"]["P5"]["done"])
        for reason in ("irreducible_assembler_failure", "historical_unrecoverable"):
            wrong = {("p", "velvet", "execution"): reason}
            self.assertFalse(GRAPH.query(Context(p, facts, resolutions=wrong))["nodes"]["P5"]["done"])
        resolutions = {("p", "velvet", "execution"): "infrastructure_unavailable"}
        self.assertTrue(GRAPH.query(Context(p, facts, resolutions=resolutions))["nodes"]["P5"]["done"])
        arms["velvet"] = {"status": "failed"}
        failed = panel(physical=("p",), synthetic=("s",),
                       rows=(row("p", arms), row("s", good_arms())))
        self.assertFalse(GRAPH.query(Context(failed, facts,
                                             resolutions=resolutions))["nodes"]["P5"]["done"])

    def test_p5_historical_metric_resolution(self):
        arms = good_arms()
        del arms["iva"]["metrics"]["retired_instructions"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", good_arms())))
        resolutions = {("p", "iva", "retired_instructions"): "historical_unrecoverable"}
        state = GRAPH.query(Context(p, frozenset({"px_and_remap_complete"}),
                                    resolutions=resolutions))
        self.assertTrue(state["nodes"]["P5"]["done"])
        self.assertFalse(Complete(q.QT_PLUS.evaluate(p)))

    def test_p5_is_independent_of_scientific_passes(self):
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", good_arms(covered_alignment=900)),
                        row("s", good_arms(hybrid_alignment=900))))
        state = GRAPH.query(Context(p, frozenset(FACTS)))
        self.assertEqual(state["nodes"]["P5"]["depends_on"], ["PX"])
        self.assertEqual(state["nodes"]["P5"]["ancestors"], ["PX"])
        self.assertTrue(state["nodes"]["P5"]["done"])
        self.assertFalse(state["nodes"]["P2"]["done"])
        self.assertFalse(state["nodes"]["Beta Release"]["done"])
        arms = good_arms(covered_alignment=900)
        del arms["iva"]["metrics"]["retired_instructions"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", good_arms(hybrid_alignment=900))))
        state = GRAPH.query(Context(p, frozenset({"px_and_remap_complete"})))
        self.assertIn("P5", state["ready"])
        self.assertIn("P0", state["ready"])
        self.assertIn("P1", state["ready"])
        self.assertNotIn("Tag", state["nodes"])

    def test_provisional_anchor_preserves_p0_but_blocks_candidate_launches(self):
        synthetic = good_arms()
        del synthetic["ivanka"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", good_arms()), row("s", synthetic)))
        context = Context(p, frozenset(FACTS),
                          candidate_selection={"target_provisional": True})
        state = GRAPH.query(context)
        self.assertTrue(state["nodes"]["P0"]["done"])
        self.assertFalse(state["nodes"]["P1"]["done"])
        self.assertNotIn("P1", state["ready"])
        self.assertIn("P1", state["blocked"])
        self.assertEqual(state["nodes"]["P1"]["launch_blocked_by"], ["CandidateSelection"])
        self.assertIn("CandidateSelection", state["ready"])
        self.assertIn("EvidenceCollection", state["ready"])
        self.assertEqual(state["nodes"]["P5"]["depends_on"], ["PX"])
        self.assertIn("P5", state["ready"])  # rival/evidence work can proceed
        pending = state["nodes"]["EvidenceCollection"]["check"]["pending"]
        candidate = [r for r in pending if r["tool"] == "ivanka" and r["metric"] == "execution"]
        self.assertEqual(len(candidate), 1)
        self.assertTrue(candidate[0]["launch_deferred"])
        group = next(g for g in state["nodes"]["P5"]["check"]["pending_groups"]
                     if g["action"] == "defer_candidate_execution_until_target_selected")
        self.assertEqual(group["count"], 1)
        self.assertTrue(group["launch_deferred"])
        explicit = GRAPH.query(Context(p, frozenset(FACTS),
                                       candidate_selection={"target_provisional": False}))
        self.assertIn("P1", explicit["ready"])
        self.assertFalse(explicit["nodes"]["P1"]["launch_blocked_by"])
        self.assertFalse(any(g["launch_deferred"]
                             for g in explicit["nodes"]["P5"]["check"]["pending_groups"]))
        self.assertEqual(GRAPH.query(context), state)

    def test_provisional_unmeasured_physical_blocks_p0_too(self):
        arms = good_arms()
        del arms["ivanka"]
        p = panel(physical=("p",), synthetic=("s",),
                  rows=(row("p", arms), row("s", good_arms())))
        state = GRAPH.query(Context(p, candidate_selection={"target_provisional": True}))
        self.assertEqual(state["nodes"]["P0"]["launch_blocked_by"], ["CandidateSelection"])
        self.assertNotIn("P0", state["ready"])
        self.assertIn("PX", state["ready"])
        self.assertIn("Infrastructure", state["ready"])

    def test_generalization_audit_is_independent_and_current(self):
        facts = frozenset(set(FACTS) - {"current_generalization_audit_verified"})
        before = GRAPH.query(Context(good_panel(), facts))
        self.assertIn("GeneralizationAudit", before["ready"])
        self.assertEqual(before["nodes"]["GeneralizationAudit"]["depends_on"], [])
        self.assertNotIn("GeneralizationAudit", before["nodes"]["Beta Release"]["ancestors"])
        after = GRAPH.query(Context(good_panel(), frozenset(FACTS)))
        self.assertIn("GeneralizationAudit", after["completed"])
        self.assertIn("GeneralizationAudit", GRAPH.query(Context(good_panel(), facts))["ready"])

    def test_production_track_follows_beta_release_independently(self):
        milestones = ("OutputLocking", "BlindTest", "RealisticCohort", "ModelCore",
                      "ComplexityBounds")
        milestone_facts = {"output_locking_complete", "blind_test_ready",
                           "realistic_cohort_complete", "model_core_complete",
                           "complexity_bounds_complete"}
        production = milestone_facts | {"production_workplan_integrated",
                                        "production_release_verified"}
        state = GRAPH.query(Context(good_panel(), frozenset(set(FACTS) - production)))
        beta = state["nodes"]["Beta Release"]
        self.assertTrue(beta["done"])
        self.assertFalse(set(beta["ancestors"]) & {
            *milestones, "ProductionMilestones", "ProductionIntegration",
            "Production Release"})
        # Milestones 1 to 3 start together; the core waits for all three and
        # the bounds wait for the core (Intent 027's recorded order).
        self.assertEqual(sorted(set(milestones) & set(state["ready"])),
                         ["BlindTest", "OutputLocking", "RealisticCohort"])
        self.assertEqual(state["nodes"]["ModelCore"]["blocked_by"],
                         ["OutputLocking", "BlindTest", "RealisticCohort"])
        self.assertEqual(state["nodes"]["ComplexityBounds"]["blocked_by"], ["ModelCore"])
        self.assertEqual(state["nodes"]["ProductionMilestones"]["blocked_by"],
                         list(milestones))
        self.assertEqual(state["nodes"]["ProductionIntegration"]["blocked_by"],
                         ["ProductionMilestones"])
        locked = GRAPH.query(Context(good_panel(), frozenset(
            set(FACTS) - (production - {"output_locking_complete"}))))
        self.assertIn("OutputLocking", locked["completed"])
        self.assertEqual(locked["nodes"]["ModelCore"]["blocked_by"],
                         ["BlindTest", "RealisticCohort"])
        joined = GRAPH.query(Context(good_panel(), frozenset(
            set(FACTS) - {"production_workplan_integrated", "production_release_verified"})))
        self.assertIn("ProductionMilestones", joined["completed"])
        self.assertIn("ProductionIntegration", joined["ready"])
        self.assertEqual(state["nodes"]["Production Release"]["depends_on"],
                         ["ProductionIntegration", "Beta Release"])
        self.assertIn("Production Release", state["blocked"])
        self.assertNotIn("Release", state["nodes"])
        integrated = GRAPH.query(Context(good_panel(), frozenset(
            set(FACTS) - {"production_release_verified"})))
        self.assertTrue(set(beta["ancestors"]) <
                        set(integrated["nodes"]["Production Release"]["ancestors"]))
        self.assertIn("Production Release", integrated["ready"])
        no_beta = GRAPH.query(Context(good_panel(), frozenset(
            set(FACTS) - {"current_full_certificate_verified"})))
        self.assertFalse(no_beta["nodes"]["Production Release"]["done"])
        self.assertEqual(no_beta["nodes"]["Production Release"]["blocked_by"],
                         ["Beta Release"])
        done = GRAPH.query(Context(good_panel(), frozenset(FACTS)))
        self.assertIn("Production Release", done["completed"])

    def test_dag_rejects_cycles_unknown_dependencies_and_duplicates(self):
        yes = lambda _: result(True)
        for nodes in ((Node("a", yes, "", ("a",)),),
                      (Node("a", yes, "", ("missing",)),),
                      (Node("a", yes, "", work_requires=("missing",)),),
                      (Node("a", yes, "", work_requires=("b",)),
                       Node("b", yes, "", ("a",))),
                      (Node("a", yes, ""), Node("a", yes, ""))):
            with self.assertRaises(ValueError):
                WorkGraph(nodes)

    def test_cli_query_untrusted_facts_explicit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "panel.json"
            path.write_text(json.dumps({"physical": ["p"], "synthetic": [],
                                        "rows": [row("p", good_arms())],
                                        "px_and_remap_complete": True}))
            proc = subprocess.run([sys.executable, "-m", "benchmarks.qualification_cli",
                                   str(path), "--work"], check=True, text=True,
                                  capture_output=True)
            report = json.loads(proc.stdout)
            self.assertFalse(report["qualification_claim"])
            self.assertIn("PX", report["results"]["ready"])
            self.assertEqual(report["supplied_work_facts"], [])


if __name__ == "__main__":
    unittest.main()
