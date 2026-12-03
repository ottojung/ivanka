"""A reference-similarity improvement can be a known-truth regression."""
import random
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded import panel_truth_concordance as c


class PanelTruthConcordance(unittest.TestCase):
    def test_supported_insertion_counterexample(self):
        rng=random.Random(14)
        ref="".join(rng.choice("ACGT") for _ in range(200))
        insertion="".join(rng.choice("ACGT") for _ in range(30))
        truth=ref[:100]+insertion+ref[100:]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"truth.fasta"
            path.write_text(">truth\n"+truth+"\n")
            manifest={"score_model_revision":2,"nominal_fractions":[1.0]}
            result=c.compare([truth],[ref],manifest,path,(("proxy",ref),))
            self.assertEqual(result["left"]["truth_score"],10000)
            self.assertGreater(result["left_minus_right_truth_score"],0)
            self.assertLess(result["left_minus_right_panel_score"],0)
            self.assertEqual(result["relation"],"inversion")
            self.assertEqual(c.compare([ref],[truth],manifest,path,(("proxy",ref),))["relation"],"inversion")

    def test_multi_truth_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"truth.fasta"
            path.write_text(">one\nACGTACGT\n>two\nACGTAAAA\n")
            with self.assertRaisesRegex(ValueError,"one abundant"):
                c.compare(["ACGTACGT"],["ACGTAAAA"],
                          {"score_model_revision":2,"nominal_fractions":[0.7,0.3]},
                          path,(("proxy","ACGTACGT"),))

    def test_relations(self):
        self.assertEqual(c.relation(1,1),"agreement")
        self.assertEqual(c.relation(-1,-1),"agreement")
        self.assertEqual(c.relation(1,-1),"inversion")
        self.assertEqual(c.relation(0,0),"both_tie")
        self.assertEqual(c.relation(1,0),"panel_tie")
        self.assertEqual(c.relation(0,1),"truth_tie_panel_difference")

    def test_authentication_and_empty_covered_consensus(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            paths={k:root/k for k in ("left_consensus","right_consensus","manifest","truth")}
            paths["truth"].write_text(">truth\nACGTACGT\n")
            paths["left_consensus"].write_text("consensus-percent-cutoff,sequence\nMAX,ACGTACGT\n")
            paths["right_consensus"].write_text("consensus-percent-cutoff,sequence\n")
            paths["manifest"].write_text(json.dumps({"score_model_revision":2,
                "nominal_fractions":[1.0],"truth_is_evaluation_only":True,
                "sha256":{"hidden-truth/haplotypes.fasta":c.digest(paths["truth"])}}))
            pins={key:c.digest(path) for key,path in paths.items()}
            panel=(("proxy","ACGTACGT"),)
            result=c.authenticated(paths,pins,panel,expected_panel=c.panel_sha256(panel))
            self.assertEqual(result["left"]["truth_score"],10000)
            self.assertEqual(result["right"]["truth_score"],0)
            self.assertEqual(result["right"]["panel_score"],0)
            paths["right_consensus"].write_text("wrong schema\n")
            with self.assertRaisesRegex(ValueError,"input hash differs"):
                c.authenticated(paths,pins,panel,expected_panel=c.panel_sha256(panel))

    def test_roster_winner_loss_preserves_ties_and_missingness(self):
        scores = {"a": {"truth": 10000, "panel": 500},
                  "b": {"truth": 9000, "panel": 500},
                  "c": {"truth": 9500, "panel": 400}}
        row = c.compare_roster(scores)
        self.assertEqual(row["truth_winners"], ["a"])
        self.assertEqual(row["panel_winners"], ["a", "b"])
        self.assertEqual(row["winner_relation"], "partial_overlap")
        self.assertEqual(row["panel_winner_truth_loss_min"], 0)
        self.assertEqual(row["panel_winner_truth_loss_max"], 1000)
        self.assertEqual(row["pair_relations"],
                         {"panel_tie": 1, "agreement": 1, "inversion": 1})
        scores["b"]["panel"] = 600
        disjoint = c.compare_roster(scores)
        self.assertEqual(disjoint["winner_relation"], "disjoint")
        self.assertEqual(disjoint["panel_winner_truth_loss_min"], 1000)
        self.assertEqual(disjoint["panel_winner_truth_loss_max"], 1000)
        summary = c.summarize_rosters({"first": scores, "second": {
            "x": {"truth": 9000, "panel": 400},
            "y": {"truth": 9000, "panel": 400}}})
        self.assertEqual(summary["cases"], 2)
        self.assertEqual(summary["unavoidable_truth_loss_cases"], 1)
        self.assertEqual(summary["possible_truth_loss_cases"], 1)
        self.assertEqual(summary["mean_unavoidable_truth_loss"], 500)
        self.assertEqual(summary["mean_worst_tie_truth_loss"], 500)

    def test_roster_requires_actual_finite_scores(self):
        with self.assertRaisesRegex(ValueError, "at least two"):
            c.compare_roster({"a": {"truth": 100, "panel": 1}})
        for invalid in (None, float("nan"), float("inf"), True, -1, 10001):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, "truth"):
                    c.compare_roster({"a": {"truth": invalid, "panel": 1},
                                      "b": {"truth": 0, "panel": 0}})
        self.assertIsNone(c.summarize_rosters({})["mean_unavoidable_truth_loss"])
