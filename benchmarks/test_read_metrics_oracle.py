import itertools
import math
import random
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import replace

from benchmarks.read_metrics_oracle import (Config, evaluate, rc, fragment_count, pair_nll,
                                            seeded_pair_stats, nonredundant_run, bounded_fasta,
                                            original_pair_sample, trim_adapter, ADAPTERS)
from benchmarks.read_metrics_stage_policy import (evaluate_stages, production_config,
                                                  require_production_config,
                                                  describe_production_likelihood_policy)


class ReadMetricsOracleTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(1024)
        self.genome = "".join(rng.choice("ACGT") for _ in range(60))
        self.cfg = Config(k=7, min_q=15, min_pairs=1, insert_min=16,
                          insert_max=16, max_pairs=100,
                          likelihood_base_budget=1000000)
        self.pairs = self.make_pairs(self.genome)

    def make_pairs(self, genome):
        return [((genome[i:i+10], "I"*10),
                 (rc(genome[i+6:i+16]), "I"*10))
                for i in range(len(genome)-15)]

    def score(self, seqs, pairs=None, cfg=None):
        return evaluate(seqs, self.pairs if pairs is None else pairs,
                        cfg or self.cfg)["values"]

    def test_perfect(self):
        s = self.score([self.genome])
        self.assertEqual(s["read_kmer_precision"], 1)
        self.assertEqual(s["read_kmer_recall"], 1)
        self.assertEqual(s["exact_paired_read_consistency"], 1)
        self.assertEqual(s["read_supported_continuity_nt"], 60)
        self.assertGreater(s["oracle_mean_pair_nll"], 0)

    def test_fragmentation(self):
        full = self.score([self.genome])
        fragments = [self.genome[:35], self.genome[25:]]
        s = self.score(fragments)
        self.assertEqual(s["read_kmer_recall"], 1)
        self.assertEqual(s["read_kmer_precision"], 1)
        self.assertLess(s["read_supported_continuity_nt"], full["read_supported_continuity_nt"])
        self.assertLess(s["exact_paired_read_consistency"], 1)

    def test_reverse_complement_and_duplicate(self):
        expected = self.score([self.genome])
        self.assertEqual(expected, self.score([rc(self.genome)]))
        self.assertEqual(expected, self.score([self.genome, self.genome, rc(self.genome)]))

    def test_substitution_deletion_false_join(self):
        g = self.genome
        changed = g[:25]+("A" if g[25] != "A" else "C")+g[26:]
        full = self.score([g])
        for bad in (changed, g[:25]+g[35:], g[30:]+g[:30]):
            with self.subTest(bad=bad):
                s = self.score([bad])
                self.assertLess(s["read_kmer_recall"], 1)
                self.assertLess(s["read_kmer_precision"], 1)
                self.assertLess(s["exact_paired_read_consistency"], 1)
                self.assertLess(s["read_supported_continuity_nt"], full["read_supported_continuity_nt"])
                self.assertGreater(s["oracle_mean_pair_nll"], full["oracle_mean_pair_nll"])

    def test_empty_missing_and_low_depth(self):
        s = self.score([])
        self.assertEqual(s["read_kmer_recall"], 0)
        self.assertIsNone(s["read_kmer_precision"])
        self.assertEqual(s["read_supported_continuity_nt"], 0)
        self.assertEqual(s["exact_paired_read_consistency"], 0)
        self.assertTrue(all(x is None for x in self.score([self.genome], []).values()))
        s = self.score([self.genome], cfg=replace(self.cfg,min_pairs=100))
        self.assertIsNone(s["read_kmer_recall"])
        self.assertIsNone(s["read_kmer_precision"])
        self.assertIsNone(s["read_supported_continuity_nt"])

    def test_distinct_pair_support_quality_and_ambiguity(self):
        p = (("AAAAAAA", "I"*7), ("TTTTTTT", "I"*7))
        cfg = replace(self.cfg, k=4, min_pairs=2, insert_min=7, insert_max=7)
        self.assertIsNone(self.score(["AAAAAAA"], [p], cfg)["read_kmer_recall"])
        self.assertEqual(self.score(["AAAAAAA"], [p,p], cfg)["read_kmer_recall"], 1)
        p = (("AAAANAA", "I"*7), ("TTTTTTT", "!"*7))
        s = self.score(["AAAAAAA"], [p], replace(cfg,min_pairs=1))
        self.assertEqual(s["read_kmer_recall"], 1)
        self.assertEqual(s["exact_paired_read_consistency"], 0)

    def test_two_variants(self):
        rng = random.Random(2024)
        b = "".join(rng.choice("ACGT") for _ in range(60))
        pairs = self.pairs + self.make_pairs(b)
        one = self.score([self.genome], pairs)
        both = self.score([self.genome,b], pairs)
        self.assertEqual(both["read_kmer_recall"], 1)
        self.assertGreater(both["read_kmer_recall"], one["read_kmer_recall"])
        self.assertEqual(both["exact_paired_read_consistency"], 1)
        self.assertLess(both["oracle_mean_pair_nll"], one["oracle_mean_pair_nll"])

    def test_budgets_are_not_partial_values(self):
        result = evaluate([self.genome], self.pairs,
                          replace(self.cfg, likelihood_base_budget=0))
        self.assertEqual(result["likelihood_status"], "budget_exceeded")
        self.assertIsNone(result["values"]["oracle_mean_pair_nll"])
        self.assertEqual(result["values"]["read_kmer_recall"], 1)
        with self.assertRaises(ValueError):
            self.score([self.genome], cfg=replace(self.cfg,max_unique_windows=1))

    def test_fragment_model_normalized(self):
        cfg = replace(self.cfg, insert_min=2, insert_max=3)
        seq = "ACGT"
        n = fragment_count(seq,1,1,cfg)
        self.assertEqual(n,5)
        total = 0.
        for a,b in itertools.product("ACGT",repeat=2):
            total += math.exp(-pair_nll([seq],(a,"I"),(b,"I"),cfg,[n]))
        self.assertAlmostEqual(total,1.)

    def test_seeded_likelihood_bound_and_tolerant_completeness(self):
        rng = random.Random(222)
        cfg = replace(self.cfg, seed_blocks=3, insert_min=4, insert_max=6)
        for _ in range(40):
            seq = "".join(rng.choice("ACGT") for _ in range(8))
            a = "".join(rng.choice("ACGTN") for _ in range(4))
            b = "".join(rng.choice("ACGTN") for _ in range(3))
            left, right = (a,"I"*4), (b,"I"*3)
            n = fragment_count(seq,4,3,cfg)
            exact = pair_nll([seq],left,right,cfg,[n])
            approximate, count = seeded_pair_stats([seq],left,right,cfg,[n],[100000])
            self.assertGreaterEqual(approximate+1e-12,exact)
            expected = 0
            for oriented in (seq,rc(seq)):
                for length in range(4,7):
                    for start in range(len(seq)-length+1):
                        x = oriented[start:start+4]
                        y = rc(oriented[start+length-3:start+length])
                        expected += (sum(i!=j for i,j in zip(a,x)) <= 2 and
                                     sum(i!=j for i,j in zip(b,y)) <= 2)
            self.assertEqual(count, expected)

    def test_nonredundant_run_matches_brute_force(self):
        rng = random.Random(333)
        for _ in range(50):
            run = [rng.choice("ABCDE") for _ in range(15)]
            best, expected = {}, {}
            nonredundant_run(run,7,best)
            for i in range(len(run)):
                for j in range(i+1,len(run)+1):
                    words = run[i:j]
                    if len(words) == len(set(words)):
                        for word in words:
                            expected[word] = max(expected.get(word,0),len(words)+6)
            self.assertEqual(best,expected)

    def test_seed_budget_and_missing_fasta(self):
        result = evaluate([self.genome], self.pairs,
                          replace(self.cfg, seeded_candidate_budget=0))
        self.assertIsNone(result["values"]["seeded_mean_pair_nll_upper_bound"])
        self.assertIsNone(result["values"]["paired_read_consistency"])
        self.assertEqual(result["seeded_likelihood_status"],"budget_exceeded")
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"x.fasta"
            with self.assertRaises(FileNotFoundError):
                list(bounded_fasta(path,100))
            path.write_text(">a\nACGT\n>b\nACGT\n")
            self.assertEqual(list(bounded_fasta(path,8)),["ACGT","ACGT"])
            with self.assertRaises(ValueError):
                list(bounded_fasta(path,7))

    def test_no_reward_for_tandem_repeat_padding(self):
        cfg = replace(self.cfg,k=4,insert_min=8,insert_max=8)
        g = "ACGTTTGA"*4
        pairs = [(("ACGTTTGA","I"*8),(rc("ACGTTTGA"),"I"*8))]
        x = self.score([g],pairs,cfg)
        y = self.score([g*5],pairs,cfg)
        self.assertEqual(x["read_supported_continuity_nt"],y["read_supported_continuity_nt"])

    def test_candidate_independent_adapter_trimming(self):
        tail = ADAPTERS[0][:18]
        read = ("CGTACGTA"+tail, "I"*26)
        self.assertEqual(trim_adapter(read,12), ("CGTACGTA","I"*8))
        self.assertEqual(trim_adapter(read,0),read)
        interior = ("C"+tail+"TTTT", "I"*23)
        self.assertEqual(trim_adapter(interior,12),interior)
        cfg = replace(self.cfg, adapter_trim_min=12)
        pairs = [((a+tail,aq+"I"*18),(b+tail,bq+"I"*18))
                 for (a,aq),(b,bq) in self.pairs]
        observed = evaluate([self.genome],pairs,cfg)
        self.assertEqual(observed["values"],self.score([self.genome]))
        self.assertEqual(observed["counts"]["adapter_trimmed_mates"],2*len(pairs))

    def test_bottom_k_original_pairs(self):
        with TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"R1.fastq",Path(tmp)/"R2.fastq"
            def write(path,mate,reverse=False):
                ids = list(range(20))
                if reverse:
                    ids.reverse()
                path.write_text("".join(
                    f"@id{i}/{mate}\n{self.genome[i:i+10]}\n+\nIIIIIIIIII\n"
                    for i in ids))
            write(a,1)
            write(b,2)
            sampled,total = original_pair_sample(a,b,5)
            self.assertEqual(total,20)
            self.assertEqual(len(sampled),5)
            self.assertEqual(original_pair_sample(a,b,5),(sampled,20))
            write(a,1,True)
            write(b,2,True)
            self.assertEqual(original_pair_sample(a,b,5),(sampled,20))
            write(b,2)
            with self.assertRaises(ValueError):
                original_pair_sample(a,b,5)

    def test_empty_pairs_status_is_no_reads_not_zero(self):
        result = evaluate([self.genome], [], self.cfg)
        self.assertTrue(all(value is None for value in result["values"].values()))
        self.assertEqual(result["likelihood_status"], "no_reads")
        self.assertEqual(result["seeded_likelihood_status"], "no_reads")
        self.assertEqual(result["counts"]["pairs"], 0)

    def test_pair_geometry_rejects_improper_inserts(self):
        cfg = replace(self.cfg, insert_min=60,insert_max=60)
        s = self.score([self.genome], [self.pairs[10]], cfg)
        self.assertEqual(s["exact_paired_read_consistency"],0)

    def test_unmapped_foreign_reads_use_full_denominators(self):
        genome = "ACGT"*15
        foreign = "A"*60
        cfg = replace(self.cfg, k=7, min_pairs=1,
                      insert_min=16, insert_max=16)
        genome_pairs = [((genome[i:i+10], "I"*10),
                         (rc(genome[i+6:i+16]), "I"*10))
                        for i in range(len(genome)-15)]
        foreign_pairs = [((foreign[i:i+10], "I"*10),
                          (rc(foreign[i+6:i+16]), "I"*10))
                         for i in range(len(foreign)-15)]
        foreign_only = evaluate([genome], foreign_pairs, cfg)
        values = foreign_only["values"]
        self.assertEqual(values["read_kmer_recall"], 0)
        self.assertEqual(values["read_kmer_precision"], 0)
        self.assertEqual(values["read_supported_continuity_nt"], 0)
        self.assertEqual(values["exact_paired_read_consistency"], 0)
        self.assertIsNotNone(values["oracle_mean_pair_nll"])
        mixed = genome_pairs + foreign_pairs
        combined = evaluate([genome], mixed, cfg)
        combined_values = combined["values"]
        self.assertGreater(combined_values["read_kmer_recall"], 0)
        self.assertLess(combined_values["read_kmer_recall"], 1)
        self.assertLess(combined_values["exact_paired_read_consistency"], 1)
        self.assertGreater(combined_values["exact_paired_read_consistency"], 0)
        self.assertEqual(combined["counts"]["pairs"], len(mixed))

    def test_stage_reporting_shares_pairs_and_separates_native_final(self):
        native = [self.genome[:35], self.genome[25:]]
        final = [self.genome]
        stages = evaluate_stages({"native": native, "covered": final,
                                  "uncovered": final}, self.pairs, self.cfg)
        self.assertEqual(set(stages), {"native", "covered", "uncovered"})
        counts = {name: report["counts"]["pairs"] for name, report in stages.items()}
        self.assertEqual(set(counts.values()), {len(self.pairs)})
        self.assertLess(stages["native"]["values"]["read_supported_continuity_nt"],
                        stages["covered"]["values"]["read_supported_continuity_nt"])
        self.assertLess(stages["native"]["values"]["exact_paired_read_consistency"], 1)
        self.assertEqual(stages["covered"]["values"],
                         evaluate(final, self.pairs, self.cfg)["values"])
        empty = evaluate_stages({"native": [], "covered": final}, self.pairs, self.cfg)
        self.assertEqual(empty["native"]["values"]["read_kmer_recall"], 0)
        self.assertEqual(empty["native"]["values"]["read_supported_continuity_nt"], 0)
        nor = evaluate_stages({"native": final, "covered": final}, [], self.cfg)
        self.assertTrue(all(value is None for value in nor["native"]["values"].values()))
        self.assertTrue(all(value is None for value in nor["covered"]["values"].values()))
        with self.assertRaises(ValueError):
            evaluate_stages({}, self.pairs, self.cfg)

    def test_production_likelihood_policy_pins_duplicates_and_noise(self):
        cfg = production_config()
        self.assertEqual(cfg, Config())
        require_production_config(cfg)
        with self.assertRaises(ValueError):
            require_production_config(replace(self.cfg, noise=0.02))
        policy = describe_production_likelihood_policy()
        self.assertEqual(policy["schema"], "read-metrics-production-v1")
        self.assertIn("UPPER BOUND", policy["approximations"])
        self.assertIn("collapsed", policy["generative_model"])
        self.assertIn("1%", policy["generative_model"])
        self.assertEqual(policy["metrics"]["seeded_mean_pair_nll_upper_bound"]["unit"],
                         "nats / pair")
        self.assertEqual(policy["metrics"]["seeded_mean_pair_nll_upper_bound"]["direction"],
                         "lower")
        full = evaluate([self.genome], self.pairs, self.cfg)
        dup = evaluate([self.genome, self.genome, rc(self.genome)], self.pairs, self.cfg)
        self.assertEqual(full["values"], dup["values"])
        foreign = [(("A" * 10, "I" * 10), (rc("A" * 10), "I" * 10))]
        s = evaluate(["ACGT" * 15], foreign, self.cfg)["values"]
        self.assertEqual(s["read_kmer_recall"], 0)
        self.assertTrue(s["oracle_mean_pair_nll"] > 0 and s["seeded_mean_pair_nll_upper_bound"] > 0)
        seeded = full["values"]["seeded_mean_pair_nll_upper_bound"]
        exact = full["values"]["oracle_mean_pair_nll"]
        self.assertGreaterEqual(seeded + 1e-12, exact)

    def test_internal_repeat_collapse_avoids_double_count(self):
        repeat = "ACGT"*15
        collapsed = "ACGT"*6
        cfg = replace(self.cfg, k=7, min_pairs=1,
                      insert_min=16, insert_max=16)
        pairs = [((repeat[i:i+10], "I"*10),
                  (rc(repeat[i+6:i+16]), "I"*10))
                 for i in range(len(repeat)-15)]
        full = evaluate([repeat], pairs, cfg)
        slim = evaluate([collapsed], pairs, cfg)
        self.assertEqual(slim["values"]["read_kmer_recall"], 1)
        self.assertEqual(slim["values"]["read_kmer_precision"], 1)
        self.assertEqual(full["values"]["read_kmer_recall"], 1)
        self.assertEqual(full["values"]["read_kmer_precision"], 1)
        self.assertEqual(slim["values"]["read_supported_continuity_nt"],
                         full["values"]["read_supported_continuity_nt"])
        self.assertEqual(slim["values"]["exact_paired_read_consistency"],
                         full["values"]["exact_paired_read_consistency"])
        padded = evaluate([repeat, repeat, rc(repeat)], pairs, cfg)
        self.assertEqual(padded["values"], full["values"])


if __name__ == "__main__":
    unittest.main()
