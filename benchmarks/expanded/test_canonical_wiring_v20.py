"""Focused tests for the v20 canonical wiring, H0 and decision rules."""
import unittest

from .canonical_wiring_v20 import (DENSE_SEEDS, NEW_DIAGNOSTIC_SEEDS,
                                  decide, h0_accepted, prefix_extension)

PRIMARY = "ACGTTGCAAGTCCTAGGCTAACGTACGTACGTAGGCTA"


def row(value, contigs=1):
    return {"truth31_union_recovery": value, "contig_count": contigs}


def panel_one(index, clamp=0.99, retain2=0.99):
    target = DENSE_SEEDS[index]
    return {seed: {"off": row(0.99), "on64": row(0.99),
                   "clamp": row(clamp),
                   "retain2": row(retain2 if seed == target else clamp)}
            for seed in DENSE_SEEDS}


def panel(clamp=0.99, retain2=0.99, extra_at=()):
    return {seed: {"off": row(0.99), "on64": row(0.99),
                   "clamp": row(clamp),
                   "retain2": row(retain2, 2 if seed in extra_at else 1)}
            for seed in DENSE_SEEDS}


def diagnostic(clamp=0.99, retain2=0.99):
    return {seed: {"clamp": row(clamp), "retain2": row(retain2)}
            for seed in NEW_DIAGNOSTIC_SEEDS}


def sealed(clamp_t=0.86785, retain2_t=0.86785, same=True):
    fixed = PRIMARY if same else PRIMARY[5:]
    return {seed: {"clamp": row(clamp_t), "retain2": row(retain2_t),
                   "clamp_contigs": [PRIMARY], "retain2_contigs": [fixed]}
            for seed in (25131, 25146, 25112)}


def burden(extra=True, supported=True):
    return {"at_most_one_extra": extra, "added_truth_supported": supported}


class PrefixExtensionTest(unittest.TestCase):
    def test_equal_is_prefix(self):
        self.assertTrue(prefix_extension(PRIMARY, PRIMARY))

    def test_reverse_complement_is_prefix(self):
        self.assertTrue(prefix_extension(PRIMARY, h0_revcomp(PRIMARY)))

    def test_extension_at_left_end(self):
        self.assertTrue(prefix_extension(PRIMARY, PRIMARY + "AAA"))

    def test_right_end_extension_requires_matching_orientation(self):
        # revcomp(fixed) starts with base iff fixed ends with revcomp(base).
        self.assertFalse(prefix_extension(PRIMARY, "TTT" + PRIMARY))
        self.assertTrue(prefix_extension(PRIMARY, "AAA" + h0_revcomp(PRIMARY)))

    def test_mismatch_is_not_prefix(self):
        self.assertFalse(prefix_extension(PRIMARY, "GGG" + PRIMARY[3:]))
        self.assertFalse(prefix_extension(PRIMARY, PRIMARY[3:]))

    def test_shorter_fixed_is_not_prefix(self):
        self.assertFalse(prefix_extension(PRIMARY, PRIMARY[:-4]))


def h0_revcomp(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


class H0Test(unittest.TestCase):
    def test_canonical_equality_accepts_orientation(self):
        self.assertTrue(h0_accepted([PRIMARY], [h0_revcomp(PRIMARY)],
                                    0.86785, 0.86785))

    def test_canonical_equality_accepts_exact(self):
        self.assertTrue(h0_accepted([PRIMARY], [PRIMARY], 0.5, 0.5))

    def test_changed_contig_rejects(self):
        self.assertFalse(h0_accepted([PRIMARY], [PRIMARY[3:]], 0.5, 0.5))

    def test_changed_score_rejects(self):
        self.assertFalse(h0_accepted([PRIMARY], [PRIMARY], 0.5, 0.5001))

    def test_extra_contig_rejects(self):
        self.assertFalse(h0_accepted([PRIMARY], [PRIMARY, "AAA"], 0.5, 0.5))


class DecideTest(unittest.TestCase):
    def test_all_conditions_hold_confirms_h0(self):
        result = decide(panel(), diagnostic(), sealed(), burden(), [])
        self.assertEqual(result["verdict"], "H0-CONFIRMED-46")
        self.assertTrue(all(result["conditions"].values()))

    def test_h0_rejected_when_output_changed(self):
        result = decide(panel(), diagnostic(), sealed(same=False), burden(), [])
        self.assertEqual(result["verdict"], "H0-REJECTED-46")
        self.assertFalse(result["conditions"]["H0-46-acceptable"])

    def test_fresh_regression_fails(self):
        result = decide(panel(clamp=0.99, retain2=0.98), diagnostic(),
                        sealed(), burden(), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_fresh_floor_preservation_fails(self):
        result = decide(panel(clamp=0.95, retain2=0.89), diagnostic(),
                        sealed(), burden(), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_too_many_burdened_seeds_fails(self):
        result = decide(panel(extra_at=(25300, 25301, 25302)), diagnostic(),
                        sealed(), burden(), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")
        self.assertEqual(result["fresh_extra_seed_count"], 3)

    def test_mean_delta_below_margin_fails(self):
        values = {seed: 0.99 for seed in DENSE_SEEDS}
        values[DENSE_SEEDS[0]] = 0.97
        fresh = {seed: {"off": row(0.99), "on64": row(0.99),
                        "clamp": row(0.995),
                        "retain2": row(values[seed])}
                 for seed in DENSE_SEEDS}
        result = decide(fresh, diagnostic(), sealed(), burden(), [])
        self.assertLess(result["fresh_mean_delta"], -0.001)
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_burden_extra_contig_fails(self):
        result = decide(panel(), diagnostic(), sealed(),
                        burden(extra=False), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_unsupported_added_contig_fails(self):
        result = decide(panel(), diagnostic(), sealed(),
                        burden(supported=False), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_diagnostic_regression_fails(self):
        result = decide(panel(), diagnostic(clamp=0.99, retain2=0.98),
                        sealed(), burden(), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_validity_failure_is_invalid(self):
        result = decide(panel(), diagnostic(), sealed(), burden(), ["V6"])
        self.assertEqual(result["verdict"], "INVALID")

    def test_regression_margin_just_above_boundary_passes(self):
        result = decide(panel_one(0, clamp=0.99, retain2=0.9855),
                        diagnostic(), sealed(), burden(), [])
        self.assertNotEqual(result["verdict"], "REGRESSION-FAILS")

    def test_regression_margin_just_below_boundary_fails(self):
        result = decide(panel_one(0, clamp=0.99, retain2=0.984),
                        diagnostic(), sealed(), burden(), [])
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")

    def test_burden_mean_just_above_margin_passes(self):
        # One seed loses 0.0035: mean delta -0.000292 > -0.001.
        result = decide(panel_one(0, clamp=0.99, retain2=0.9865),
                        diagnostic(), sealed(), burden(), [])
        self.assertGreater(result["fresh_mean_delta"], -0.001)
        self.assertNotEqual(result["verdict"], "REGRESSION-FAILS")

    def test_burden_mean_just_below_margin_fails(self):
        # One seed loses 0.0045: mean delta -0.000375 > -0.001, so use three.
        fresh = {seed: {"off": row(0.99), "on64": row(0.99),
                        "clamp": row(0.99),
                        "retain2": row(0.9855 if seed in DENSE_SEEDS[:3]
                                       else 0.99)}
                 for seed in DENSE_SEEDS}
        result = decide(fresh, diagnostic(), sealed(), burden(), [])
        self.assertLess(result["fresh_mean_delta"], -0.001)
        self.assertEqual(result["verdict"], "REGRESSION-FAILS")


if __name__ == "__main__":
    unittest.main()
