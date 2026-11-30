"""Exact input reuse must never change proof semantics or share mutable output."""
import unittest
from unittest.mock import patch

from assembler_bench import psi_matrix as matrix


class PublicPsiReuseTests(unittest.TestCase):
    def test_identical_inputs_reused_and_changed_inputs_recomputed(self):
        matrix._preview_proof.cache_clear()
        row = {"id": "R001", "results": {
            "a": {"status": "success", "score": 4, "seconds": 1},
            "b": {"status": "success", "score": 1, "seconds": 4}}}
        args = ([row], "a", "b", "alignment", 1, False)
        with patch.object(matrix, "summarize", wraps=matrix.summarize) as proof:
            first = matrix._entry(*args)
            first["subset"]["proof"]["psi1"] = 999
            second = matrix._entry(*args)
            self.assertEqual(second["subset"]["proof"]["psi1"], 3)
            self.assertEqual(proof.call_count, 1)
            row["results"]["a"]["score"] = 5
            third = matrix._entry(*args)
            self.assertEqual(third["subset"]["proof"]["psi1"], 4)
            self.assertEqual(proof.call_count, 2)
            # The private full-cohort path always invokes its own proof.
            matrix._entry(*args[:-1], True)
            matrix._entry(*args[:-1], True)
            self.assertEqual(proof.call_count, 4)
        matrix._preview_proof.cache_clear()

    def test_cached_preview_exactly_matches_uncached_summary(self):
        values = ("2", "-4", "8", "2", "0.1", "0.10", "-0.0")
        for mode in (False, True):
            self.assertEqual(matrix._preview_proof(values, mode),
                             matrix.summarize(values, search_roots=mode))
        matrix._preview_proof.cache_clear()
