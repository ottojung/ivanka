import json
import math
import random
import unittest
from unittest.mock import patch
from dataclasses import replace

import numpy as np

from benchmarks import read_metrics_abundance_mle as m
from benchmarks import read_metrics_exact_factorized as exact
from benchmarks import read_metrics_oracle as o


def compositions(total, parts):
    if parts == 1:
        yield (total,)
        return
    for first in range(total+1):
        for rest in compositions(total-first, parts-1):
            yield (first,)+rest


def simplex_grid(parts, denominator):
    for counts in compositions(denominator, parts):
        yield np.asarray(counts, dtype=float)/denominator


def read(rng, length):
    return ("".join(rng.choices("ACGTN", k=length)),
            "".join(rng.choices("!#I~", k=length)))


def problem(rng, rows, cols):
    return (rng.uniform(-9., 0., (rows, cols)),
            rng.uniform(-30., -5., rows))


class MarginalTests(unittest.TestCase):
    def test_component_marginals_match_exhaustive_oracle(self):
        rng = random.Random(7)
        for _ in range(25):
            seqs = ["".join(rng.choices("ACGTN", k=rng.randint(1, 20)))
                    for _ in range(rng.randrange(4))]
            a, b = rng.randint(1, 7), rng.randint(1, 7)
            left, right = read(rng, a), read(rng, b)
            lo = rng.randint(1, 12)
            cfg = replace(o.Config(), insert_min=lo,
                          insert_max=rng.randint(lo, 24),
                          noise=rng.choice([.01, .2, .7]))
            counts = [o.fragment_count(s, a, b, cfg) for s in seqs]
            log_noise = -sum(c != "N" for c in left[0]+right[0])*math.log(4)
            logs = m.component_marginals(seqs, left, right, cfg, counts,
                                         log_noise)
            for seq, n, value in zip(seqs, counts, logs, strict=True):
                if not n:
                    # Length-conditioned normalization: an infeasible
                    # component emits the noise distribution, not zero.
                    self.assertEqual(value, log_noise)
                    continue
                direct = -math.inf
                for oriented in (seq, o.rc(seq)):
                    for span in range(max(a, b, cfg.insert_min),
                                      min(len(seq), cfg.insert_max)+1):
                        for start in range(len(seq)-span+1):
                            score = o.emission(left[0], left[1],
                                               oriented[start:start+a])
                            score += o.emission(right[0], right[1],
                                                o.rc(oriented[start+span-b:start+span]))
                            direct = o.logadd(direct, score)
                self.assertAlmostEqual(value, direct-math.log(2*n), places=10)

    def test_duplicate_and_reverse_complement_collapse(self):
        seq = "ACGTTGCAACGT"
        pairs = [(("ACGT", "IIII"), ("TGCA", "IIII")),
                 (("GTTG", "IIII"), ("CAAC", "IIII"))]
        cfg = replace(o.Config(), insert_min=2, insert_max=10, max_pairs=2,
                      adapter_trim_min=0)
        one = m.evaluate([seq], pairs, cfg, cell_budget=10**6)
        many = m.evaluate([seq, o.rc(seq), seq, seq.lower()], pairs, cfg,
                          cell_budget=10**6)
        self.assertEqual(one["components"], 1)
        self.assertEqual(many["components"], 1)
        self.assertAlmostEqual(one["fitted"]["log_likelihood"],
                               many["fitted"]["log_likelihood"], places=12)

    def test_infeasible_components_emit_noise(self):
        pair = (("ACGTA", "IIIII"), ("TACGT", "IIIII"))
        cfg = replace(o.Config(), insert_min=4, insert_max=8, max_pairs=1,
                      adapter_trim_min=0)
        report = m.evaluate(["AC", "ACGTACGTACGTACGTACGT"], [pair], cfg,
                            cell_budget=10**6, folds=1)
        self.assertEqual(report["components"], 2)
        self.assertEqual(report["components_with_feasible_pair"], 1)
        self.assertEqual(report["always_infeasible_components"], 1)
        self.assertEqual(report["feasible_pair_counts"], [0, 1])
        self.assertEqual(report["fitted"]["status"], "fitted")
        # A pair no component can produce scores pure noise, not noise*p0.
        only_noise = m.evaluate(["AC"], [pair], cfg, cell_budget=10**6,
                                folds=1)
        self.assertEqual(only_noise["fitted"]["status"], "fitted")
        only_fit = m.fit(*m.marginal_matrix(["AC"], [pair], cfg,
                                            cell_budget=10**6)[1:3],
                         cfg.noise)
        self.assertEqual(only_fit["weights"], [1.])
        self.assertAlmostEqual(only_noise["fitted"]["log_likelihood"],
                               -10*math.log(4), places=12)
        self.assertEqual(only_noise["components_with_feasible_pair"], 0)
        empty = m.evaluate([], [pair], cfg, cell_budget=10**6, folds=1)
        self.assertEqual(empty["fitted"]["status"], "no_components")
        self.assertEqual(empty["fitted"]["support_size"], 0)
        self.assertAlmostEqual(empty["fitted"]["log_likelihood"],
                               -10*math.log(4), places=12)
        self.assertIsNone(empty["uniform_same_model_mean_log_likelihood"])
        self.assertIsNone(empty["mle_gain_over_uniform_same_model_nats"])
        no_pairs = m.evaluate([], [], cfg)
        self.assertEqual(no_pairs["pairs"], 0)
        self.assertEqual(no_pairs["components"], 0)
        self.assertIsNone(no_pairs["cross_fitted"])

    def test_work_matches_exact_evaluator(self):
        seq = "ACGTTGCAACGTACGTACGT"
        pairs = [(("ACGT", "IIII"), ("TGCA", "IIII")),
                 (("GTTG", "IIII"), ("CAAC", "IIII"))]
        cfg = replace(o.Config(), insert_min=2, insert_max=10, max_pairs=2,
                      adapter_trim_min=0, seeded_candidate_budget=10**6)
        _, _, _, work, _ = m.marginal_matrix([seq], pairs, cfg,
                                             cell_budget=10**6)
        self.assertEqual(work, exact.evaluate([seq], pairs, cfg,
                                              cell_budget=10**6)["charged_cells"])

    def test_matrix_budget_and_validation(self):
        cfg = replace(o.Config(), max_pairs=1, insert_min=2, insert_max=10,
                      adapter_trim_min=0)
        pair = (("ACGT", "IIII"), ("ACGT", "IIII"))
        with self.assertRaises(ValueError):
            m.marginal_matrix(["ACGTACGT"], [pair], cfg, cell_budget=0)
        with self.assertRaises(ValueError):
            m.marginal_matrix(["ACGTACGT"], [pair, pair], cfg, cell_budget=10**6)
        with self.assertRaises(ValueError):
            m.marginal_matrix(["Z"], [], cfg)
        with self.assertRaises(ValueError):
            m.marginal_matrix([], [(("ACG", "II"), ("AC", "II"))], cfg)
        with self.assertRaises(ValueError):
            m.marginal_matrix([], [], cfg, cell_budget=-1)
        with self.assertRaises(ValueError):
            m.marginal_matrix(["ACGTACGT"], [pair], cfg,
                              max_matrix_entries=0)
        with self.assertRaises(ValueError):
            m.marginal_matrix(["ACGT", "TGCA"], [pair, pair], cfg,
                              max_matrix_entries=3)
        seqs, logp, lognoise, work, feasible = m.marginal_matrix(["ACGT"], [],
                                                                 cfg)
        self.assertEqual(seqs, ["ACGT"])
        self.assertEqual(logp.shape, (0, 1))
        self.assertEqual(lognoise.shape, (0,))
        self.assertEqual(work, 0)
        self.assertEqual(feasible.tolist(), [0])


class FitTests(unittest.TestCase):
    def test_large_total_cancellation_does_not_reject_em_step(self):
        # Permuting row terms preserves the mathematical objective. An
        # independently rounded total can nevertheless appear smaller.
        # Mock the computed row terms, not the solver's acceptance logic.
        rng = np.random.default_rng(314)
        old = -rng.uniform(300, 1000, 1000)
        new = rng.permutation(old)
        self.assertLess(abs(math.fsum(new-old)), 1e-10)
        grad = np.array([0., 1.])
        with patch.object(m, "_log_gradient", side_effect=[(grad,old),(grad,new)]), \
                patch.object(m, "_gap_from_log_gradient", side_effect=[1., 0.]):
            result = m.fit(np.tile([-600.,-601.], (1000,1)), np.full(1000,-800.),
                           .1, max_iterations=1, tolerance=1e-6)
        self.assertEqual(result["log_likelihood"], float(new.sum()))
        self.assertTrue(result["converged"])

    def test_sparse_large_negative_marginals_reach_gap_tolerance(self):
        # Synthetic matrix, no patient data. Many pairs are better explained
        # by noise; a few strongly support individual components. The old
        # whole-total guard exits at iteration 65 above 5e-6 on pinned NumPy.
        rng = np.random.default_rng(956)
        rows, cols = 800, 9
        noise = -rng.uniform(360,420,rows)
        logp = noise[:,None]-rng.uniform(100,500,(rows,cols))
        mask = rng.random((rows,cols))<.005
        logp[mask] = (np.broadcast_to(noise[:,None],logp.shape)[mask]
                      +rng.uniform(2,200,np.count_nonzero(mask)))
        result = m.fit(logp,noise,.01,max_iterations=2000,tolerance=1e-6)
        self.assertTrue(result["converged"])
        self.assertLessEqual(result["gradient_gap_upper_bound_nats"],1e-6)
        self.assertGreaterEqual(result["log_likelihood"],
                                m.log_likelihood(logp,noise,.01,np.full(cols,1/cols)))

    def test_rejected_em_step_transitions_to_safeguarded_exchange(self):
        # A genuinely adverse floating-point EM step must not be accepted
        # or end the fit before the exchange route is tried.
        grad = np.array([0., 1.])
        old = np.array([-2., -3.])
        bad = np.array([-3., -3.])
        good = np.array([-1., -3.])
        with patch.object(m, "_log_gradient", side_effect=[(grad,old),(grad,bad),(grad,good)]), \
                patch.object(m, "_gap_from_log_gradient", side_effect=[1.,1.,0.]), \
                patch.object(m, "_exchange", return_value=np.array([.25,.75])) as exchange:
            result = m.fit(np.array([[-2.,-3.],[-3.,-2.]]),
                           np.array([-5.,-5.]), .1,
                           max_iterations=2, tolerance=1e-6)
        exchange.assert_called_once()
        np.testing.assert_array_equal(exchange.call_args.args[1], [.5,.5])
        self.assertTrue(result["converged"])
        self.assertEqual(result["weights"], [.25,.75])
        self.assertEqual(result["log_likelihood"], float(good.sum()))

    def test_relative_delta_resolves_small_exchange_cancellation(self):
        # Synthetic sparse mixture with large absolute log offsets, no
        # source data. The row-log subtraction guard alone refuses at
        # iteration 153 on the pinned numerical environment.
        rng=np.random.default_rng(2)
        rows,cols=800,64
        noise=-rng.uniform(500,900,rows)
        logp=noise[:,None]-rng.uniform(40,250,(rows,cols))
        mask=rng.random((rows,cols))<.0004
        logp[mask]=(np.broadcast_to(noise[:,None],logp.shape)[mask]
                    +rng.uniform(10,150,mask.sum()))
        with patch.object(m,"_small_step_objective_delta",return_value=None):
            prior=m.fit(logp,noise,.01,max_iterations=2000,tolerance=1e-6)
        result=m.fit(logp,noise,.01,max_iterations=2000,tolerance=1e-6)
        self.assertTrue(result["converged"])
        self.assertLessEqual(result["gradient_gap_upper_bound_nats"],1e-6)
        # Numerical libraries can round the original path differently.
        # On the reproduced refusal the recovered gap must strictly improve.
        if not prior["converged"]:
            self.assertLess(result["gradient_gap_upper_bound_nats"],
                            prior["gradient_gap_upper_bound_nats"])

    def test_relative_delta_agrees_with_high_precision_and_refuses_large_transfer(self):
        from decimal import Decimal, localcontext
        components=np.array([[-650.,-651.],[-800.,-799.],[-901.,-900.]])
        weights=np.array([.5,.5])
        candidate=np.array([.5+1e-8,.5-1e-8])
        _,logs=m._log_gradient(components,weights)
        observed=m._small_step_objective_delta(components,weights,candidate,logs)
        with localcontext() as ctx:
            ctx.prec=70
            expected=Decimal(0)
            for row in components:
                scaled=[Decimal.from_float(float(x-row.max())).exp() for x in row]
                old=sum(Decimal.from_float(float(w))*a for w,a in zip(weights,scaled))
                new=sum(Decimal.from_float(float(w))*a for w,a in zip(candidate,scaled))
                expected+=(new/old).ln()
        self.assertAlmostEqual(observed,float(expected),places=17)
        self.assertLess(observed,0.)
        self.assertIsNone(m._small_step_objective_delta(
            components,weights,np.array([1.,0.]),logs))
        self.assertEqual(m._small_step_objective_delta(components,weights,weights,logs),0.)

    def test_single_component_gap_zero(self):
        result = m.fit(np.array([[-3.], [-5.]]), np.array([-10., -12.]), .1)
        self.assertEqual(result["weights"], [1.])
        self.assertEqual(result["gradient_gap_upper_bound_nats"], 0.)
        self.assertTrue(result["converged"])

    def test_exhaustive_two_component_grid(self):
        rng = np.random.default_rng(11)
        for _ in range(10):
            logp, lognoise = problem(rng, 6, 2)
            result = m.fit(logp, lognoise, .2)
            best = max(m.log_likelihood(logp, lognoise, .2, np.array([t, 1-t]))
                       for t in np.linspace(0., 1., 2001))
            gap = result["gradient_gap_upper_bound_nats"]
            self.assertTrue(result["converged"])
            self.assertLess(gap, 1e-6)
            self.assertLessEqual(best, result["log_likelihood"]+gap+1e-10)
            self.assertGreaterEqual(result["log_likelihood"], best-gap-1e-10)

    def test_exhaustive_three_component_grid(self):
        rng = np.random.default_rng(23)
        for _ in range(4):
            logp, lognoise = problem(rng, 8, 3)
            result = m.fit(logp, lognoise, .15)
            best = max(m.log_likelihood(logp, lognoise, .15, w)
                       for w in simplex_grid(3, 60))
            gap = result["gradient_gap_upper_bound_nats"]
            self.assertTrue(result["converged"])
            self.assertLess(gap, 1e-6)
            self.assertLessEqual(best, result["log_likelihood"]+gap+1e-10)
            self.assertGreaterEqual(result["log_likelihood"], best-gap-1e-10)

    def test_gap_bounds_random_simplex_points(self):
        rng = np.random.default_rng(31)
        logp, lognoise = problem(rng, 12, 3)
        weights = np.array([.2, .3, .5])
        base = m.log_likelihood(logp, lognoise, .1, weights)
        gap = m.simplex_gap(m.gradient(logp, lognoise, .1, weights), weights)
        self.assertGreaterEqual(gap, 0.)
        for other in rng.dirichlet(np.ones(3), size=300):
            self.assertLessEqual(m.log_likelihood(logp, lognoise, .1, other),
                                 base+gap+1e-12)

    def test_simplex_gap_never_falsely_zero_on_overflow(self):
        # A probability-space gradient overflow must yield a vacuous
        # (infinite) bound, never a 0.0 optimality claim. The log-domain
        # gap used by fit() already reports inf here.
        logp = np.array([[0., -2000.]])
        lognoise = np.array([-2000.])
        weights = np.array([0., 1.])
        with np.errstate(over="ignore"):
            grad = m.gradient(logp, lognoise, .1, weights)
        self.assertTrue(np.isinf(grad).any())
        self.assertTrue(math.isinf(m.simplex_gap(grad, weights)))
        components = m._mixed_components(logp, lognoise, .1)
        log_grad, _ = m._log_gradient(components, weights)
        self.assertTrue(math.isinf(
            m._gap_from_log_gradient(log_grad, weights)))

    def test_degenerate_identical_components(self):
        logp = np.array([[-2., -2., -5.], [-3., -3., -1.], [-4., -4., -2.]])
        lognoise = np.array([-10., -8., -9.])
        result = m.fit(logp, lognoise, .1)
        weights = np.asarray(result["weights"])
        self.assertAlmostEqual(weights[0]+weights[1], 1-weights[2], places=8)
        merged = np.array([weights[0]+weights[1], 0., weights[2]])
        self.assertAlmostEqual(result["log_likelihood"],
                               m.log_likelihood(logp, lognoise, .1, merged),
                               places=9)
        self.assertLess(result["gradient_gap_upper_bound_nats"], 1e-8)

    def test_boundary_optimum_and_kkt(self):
        logp = np.array([[0., -5.], [-1., -6.]])
        lognoise = np.array([-10., -10.])
        result = m.fit(logp, lognoise, .01)
        weights = np.asarray(result["weights"])
        grad = m.gradient(logp, lognoise, .01, weights)
        self.assertGreater(weights[0], .999999)
        self.assertLess(weights[1], 1e-6)
        self.assertLess(result["gradient_gap_upper_bound_nats"], 1e-8)
        self.assertLessEqual(grad[1], grad[0]+1e-8)

    def test_infeasible_fallback_is_pure_noise(self):
        lognoise = np.array([-7.])
        self.assertAlmostEqual(
            m.log_likelihood(np.array([[-7., -7.]]), lognoise, .3,
                             np.array([.5, .5])), -7., places=12)
        cfg = replace(o.Config(), insert_min=2, insert_max=10, max_pairs=1,
                      adapter_trim_min=0, noise=.25)
        pair = (("ACGT", "IIII"), ("TGCA", "IIII"))
        report = m.evaluate(["ACGTACGT"], [pair], cfg, cell_budget=10**6, folds=1)
        self.assertEqual(report["noise"], .25)
        self.assertFalse(report["noise_fitted"])
        self.assertEqual(report["frozen_prior_comparison"],
                         "not_computed_not_comparable")
        self.assertNotIn("weights", report["fitted"])

    def test_empty_assembly_and_no_reads(self):
        lognoise = np.array([-10., -8., -6.])
        result = m.fit(np.empty((3, 0)), lognoise, .05)
        self.assertEqual(result["status"], "no_components")
        self.assertEqual(result["weights"], [])
        self.assertEqual(result["gradient_gap_upper_bound_nats"], 0.)
        self.assertTrue(result["converged"])
        self.assertAlmostEqual(result["log_likelihood"], float(lognoise.sum()),
                               places=12)
        self.assertAlmostEqual(m.log_likelihood(np.empty((3, 0)), lognoise, .05,
                                                np.empty(0)),
                               float(lognoise.sum()), places=12)
        self.assertEqual(m.gradient(np.empty((3, 0)), lognoise, .05,
                                    np.empty(0)).shape, (0,))
        no_reads = m.fit(np.empty((0, 2)), np.empty(0), .05)
        self.assertEqual(no_reads["status"], "no_reads")
        self.assertAlmostEqual(sum(no_reads["weights"]), 1.)
        self.assertEqual(no_reads["log_likelihood"], 0.)

    def test_training_fold_without_viable_components(self):
        # Every training row falls back to noise; the fit stays normalized
        # and the held-out pair still scores on the simplex.
        lognoise = np.array([-6., -6., -6., -5.])
        logp = np.array([[-6., -6.], [-6., -6.], [-6., -6.], [-1., -8.]])
        trained = m.fit(logp[:3], lognoise[:3], .1)
        self.assertEqual(trained["status"], "fitted")
        self.assertAlmostEqual(sum(trained["weights"]), 1.)
        self.assertAlmostEqual(trained["log_likelihood"], -18., places=9)
        result = m.cross_fit(logp, lognoise, .1, folds=2)
        self.assertEqual(result["score_kind"], "held_out_cross_fitted")
        self.assertEqual(sum(x["held_out_pairs"] for x in result["per_fold"]), 4)
        for record in result["per_fold"]:
            self.assertEqual(record["fit"]["status"], "fitted")
            self.assertTrue(record["fit"]["converged"])

    def test_cross_fitted_score_is_held_out_once(self):
        rng = np.random.default_rng(41)
        logp, lognoise = problem(rng, 10, 2)
        result = m.cross_fit(logp, lognoise, .15, folds=4)
        self.assertEqual(result["score_kind"], "held_out_cross_fitted")
        self.assertEqual(result["folds"], 4)
        self.assertEqual(sum(x["held_out_pairs"] for x in result["per_fold"]), 10)
        self.assertAlmostEqual(result["total_held_out_log_likelihood"],
                               sum(x["held_out_log_likelihood"]
                                   for x in result["per_fold"]), places=12)
        assignment = np.arange(10) % 4
        manual = 0.
        for fold, record in enumerate(result["per_fold"]):
            held = assignment == fold
            trained = m.fit(logp[~held], lognoise[~held], .15)
            manual += m.log_likelihood(logp[held], lognoise[held], .15,
                                       np.asarray(trained["weights"]))
        self.assertAlmostEqual(manual,
                               result["total_held_out_log_likelihood"], places=11)
        self.assertIsNone(m.cross_fit(logp[:1], lognoise[:1], .15, folds=4))
        self.assertIsNone(m.cross_fit(logp, lognoise, .15, folds=1))

    def test_evaluate_separates_fitted_and_cross_fitted(self):
        rng = random.Random(5)
        seq = "ACGTTGCAACGTACGTACGTACGT"
        pairs = [(read(rng, 5), read(rng, 6)) for _ in range(6)]
        cfg = replace(o.Config(), insert_min=2, insert_max=15, max_pairs=6,
                      adapter_trim_min=0)
        report = m.evaluate([seq], pairs, cfg, cell_budget=10**7, folds=3)
        self.assertEqual(report["schema"], m.SCHEMA)
        self.assertEqual(report["score_kind"], "in_sample_fitted")
        self.assertEqual(report["cross_fitted"]["score_kind"],
                         "held_out_cross_fitted")
        self.assertAlmostEqual(report["optimism_vs_cross_fitted_nats"],
                               report["fitted"]["log_likelihood"]
                               - report["cross_fitted"]["total_held_out_log_likelihood"],
                               places=12)
        self.assertGreaterEqual(report["mle_gain_over_uniform_same_model_nats"],
                                -1e-12)
        self.assertEqual(report["frozen_prior_comparison"],
                         "not_computed_not_comparable")
        self.assertLessEqual(report["matrix_entries"],
                             report["max_matrix_entries"])
        self.assertFalse(report["qualification_claim"])
        self.assertNotIn(seq, json.dumps(report))

    def test_near_flat_boundary_polished_with_mass_transfer(self):
        # Weak evidence for the first component: plain EM cannot
        # reach the optimum within this small iteration allowance.
        p=np.array([[-1.,-1.00001],[-2.,-2.00001]])
        noise=np.array([-8.,-8.])
        result=m.fit(p,noise,.01,max_iterations=64)
        self.assertTrue(result["converged"])
        self.assertGreater(result["exchange_steps"],0)
        self.assertEqual(result["weights"],[1.,0.])
        self.assertAlmostEqual(result["log_likelihood"],
                               m.log_likelihood(p,noise,.01,[1.,0.]))

    def test_log_domain_gap_and_zero_weight_reactivation(self):
        components=np.array([[0.,-1000.],[-1000.,0.]])
        w=np.array([1.,0.])
        grad,_=m._log_gradient(components,w)
        self.assertTrue(math.isinf(m._gap_from_log_gradient(grad,w)))
        updated=m._exchange(components,w,grad)
        np.testing.assert_allclose(updated,[.5,.5],atol=1e-14)
        grad,_=m._log_gradient(components,updated)
        self.assertLess(m._gap_from_log_gradient(grad,updated),1e-10)

    def test_nonconverged_fit_does_not_claim_certified_optimum(self):
        p=np.array([[-1.,-1.00001],[-2.,-2.00001]])
        result=m.fit(p,np.array([-8.,-8.]),.01,max_iterations=1)
        self.assertFalse(result["converged"])
        self.assertEqual(result["optimum_status"],"uncertified")
        self.assertGreater(result["gradient_gap_upper_bound_nats"],0.)

    def test_unbounded_pair_iterator_stops_at_sample_limit(self):
        from itertools import repeat
        cfg=replace(o.Config(),max_pairs=2)
        pair=(("ACGT","IIII"),("ACGT","IIII"))
        with self.assertRaisesRegex(ValueError,"pair budget"):
            m.marginal_matrix([],repeat(pair),cfg)

    def test_fit_certificate_matches_exhaustive_near_ties(self):
        rng=np.random.default_rng(81)
        for _ in range(20):
            p=rng.uniform(-1e-4,0.,(6,3))
            noise=np.full(6,-4.)
            fit=m.fit(p,noise,.1,max_iterations=300)
            self.assertTrue(fit["converged"])
            best=max(m.log_likelihood(p,noise,.1,w) for w in simplex_grid(3,15))
            self.assertLessEqual(best,fit["log_likelihood"]+fit["gradient_gap_upper_bound_nats"]+1e-10)

    def test_validation(self):
        good = np.zeros((2, 2))
        lognoise = np.zeros(2)
        for invalid in (np.array([[np.nan, 0.], [0., 0.]]),
                        np.array([[np.inf, 0.], [0., 0.]]),
                        np.array([[-np.inf, 0.], [0., 0.]])):
            with self.assertRaises(ValueError):
                m.fit(invalid, lognoise, .1)
        with self.assertRaises(ValueError):
            m.fit(good, np.zeros(1), .1)
        for noise in (0., 1., -.1, 1.1):
            with self.assertRaises(ValueError):
                m.fit(good, lognoise, noise)
        with self.assertRaises(ValueError):
            m.fit(good, lognoise, .1, max_iterations=0)
        with self.assertRaises(ValueError):
            m.fit(good, lognoise, .1, tolerance=0.)
        with self.assertRaises(ValueError):
            m.log_likelihood(good, lognoise, .1, np.array([.5, .4]))
        with self.assertRaises(ValueError):
            m.log_likelihood(good, lognoise, .1, np.array([1.2, -.2]))
        with self.assertRaises(ValueError):
            m.log_likelihood(good, lognoise, .1, np.empty(0))


if __name__ == "__main__":
    unittest.main()
