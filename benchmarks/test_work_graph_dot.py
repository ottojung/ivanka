"""Reporting follows the supplied graph rather than a separate plan."""
import unittest

from benchmarks.work_graph_dot import render


def example():
    def node(done=False, ready=False, dependencies=(), launch=()):
        return {"done": done, "ready": ready, "depends_on": list(dependencies),
                "work_requires": list(launch)}
    return {"results": {"nodes": {
        "A": node(done=True),
        "B": node(ready=True, launch=("A",)),
        "C": node(dependencies=("A", "B")),
    }}, "evidence_authentication": "signed_public_snapshot_and_shared_private_records",
        "provenance": {"snapshot": "snapshot-id", "identity": "candidate-id",
                      "main_head": "main-id", "errors": [],
                      "candidate_selection": {"target_provisional": True,
                                              "inspection_only": True}}}


class WorkGraphDotTests(unittest.TestCase):
    def test_nodes_states_and_prerequisite_styles(self):
        dot = render(example(), ["B"])
        for name, state in (("A", "Completed"), ("B", "Ready"), ("C", "Blocked")):
            self.assertIn(f'{name}\\n{state}', dot)
        self.assertIn('"A" -> "B" [style=dashed]', dot)
        self.assertIn('"A" -> "C" [style=solid]', dot)
        self.assertIn('"B" -> "C" [style=solid]', dot)
        self.assertIn('B\\nReady · selected work', dot)
        self.assertNotIn('A\\nCompleted · selected work', dot)

    def test_provenance_and_provisional_inspection(self):
        data = example()
        data["provenance"]["errors"] = ["missing evidence"]
        dot = render(data)
        for value in ("snapshot-id", "candidate-id", "main-id", "Provisional target",
                      "Inspection only", "Provenance errors", "not a live scheduling authority"):
            self.assertIn(value, dot)

    def test_unverified_report_cannot_look_like_release_proof(self):
        data = example()
        data["results"]["nodes"]["Beta Release"] = data["results"]["nodes"]["A"]
        for authentication in (None, "not_performed_by_this_evaluator"):
            with self.subTest(authentication=authentication):
                data["evidence_authentication"] = authentication
                dot = render(data)
                self.assertIn("Evidence not authenticated — not release proof", dot)
                self.assertIn('Beta Release\\nCompleted', dot)
        self.assertNotIn("Evidence not authenticated", render(example()))

    def test_unknown_names_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "existing graph nodes"):
            render(example(), ["D"])
        data = example()
        data["results"]["nodes"]["C"]["depends_on"] = ["D"]
        with self.assertRaisesRegex(ValueError, "unknown graph prerequisite"):
            render(data)


if __name__ == "__main__":
    unittest.main()
