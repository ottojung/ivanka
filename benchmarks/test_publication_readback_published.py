"""A missing cache entry reuses the exact published proof for its binding."""
import unittest

from benchmarks.assembler_bench import exact_likelihood as exact


class Store:
    revision = "v9"

    def __init__(self, proofs):
        self.proofs = proofs

    def get(self, base, stage):
        return self.proofs.get(stage)


def binding(base, stage):
    return {"base": base["id"], "stage": stage}


class PublishedFallbackTest(unittest.TestCase):
    def setUp(self):
        self.base = {"id": "x"}
        self.key = exact.digest(binding(self.base, "covered"))
        self.proof = {"binding_sha256": self.key, "value": 1.5}
        self.report = {"runs": [{"samples": [
            {"alias": "R001", "slot": {"iva": {"covered": self.proof}}}]}]}

    def readback(self, cache, checked):
        published = exact.Published(Store(cache), exact.published_proofs(self.report, "slot"))
        return exact.PublicationReadback(published, binding,
                                         lambda p, b, s: checked.append((p, s)))

    def test_missing_cache_entry_reuses_published_proof(self):
        checked = []
        self.assertEqual(self.readback({}, checked).get(self.base, "covered"), self.proof)
        self.assertEqual(checked, [(self.proof, "covered")])

    def test_cache_entry_wins_and_other_bindings_stay_absent(self):
        local = {"binding_sha256": self.key, "value": 2.0}
        self.assertEqual(self.readback({"covered": local}, []).get(self.base, "covered"), local)
        self.assertIsNone(self.readback({}, []).get(self.base, "uncovered"))

    def test_wrapper_keeps_store_attributes(self):
        self.assertEqual(exact.Published(Store({}), {}).revision, "v9")


if __name__ == "__main__":
    unittest.main()
