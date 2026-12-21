"""Release certificate and evidence-adapter check (Intent 026)."""
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks import release_certificate as rc
from benchmarks.test_workplan import good_panel
from benchmarks.workplan import Context, FACTS, GRAPH

SRC, IMG, TARGET = "a" * 40, "b" * 64, "c" * 40
PROVENANCE = {"snapshot": "d" * 40, "main_head": "e" * 40, "source": SRC, "identity": IMG}


def query_with(facts):
    def query(root, identity, tag, repository):
        context = Context(good_panel(), frozenset(facts), SRC, None)
        return dict(PROVENANCE), GRAPH.query(context)
    return query


def binding(tag, source=SRC):
    return {"tag": tag, "target": TARGET, "source": source, "identity": IMG}


def green(sha):
    return [("tests", "completed", "success"), ("lint", "completed", "success")]


class ReleaseCertificate(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.evidence = self.root / "report.json"
        self.evidence.write_text("{}")
        self.write([{"kind": "metric", "evidence": str(self.evidence)}])

    def tearDown(self):
        self.dir.cleanup()

    def write(self, records):
        (self.root / "current.json").write_text(json.dumps({"records": records}))

    def build(self, facts=FACTS, **kw):
        kw.setdefault("binding", binding)
        kw.setdefault("checks", green)
        return rc.build("v0.1.0-alpha.12", self.root, query=query_with(facts), **kw)

    def test_certificate_verifies_and_survives_its_own_fact(self):
        cert = self.build()
        self.assertEqual(cert["schema"], rc.SCHEMA)
        self.assertIn("P3", cert["prerequisites"])
        self.assertNotIn("Beta Release", cert["prerequisites"])
        records = json.loads((self.root / "current.json").read_text())["records"]
        self.write(records + [{"kind": "fact", "name": rc.RELEASE_FACT, "verified": True,
                               "evidence": str(self.evidence)}])
        report = rc.verify(cert, self.root, query=query_with(FACTS), binding=binding, checks=green)
        self.assertTrue(report["verified"])
        self.assertEqual(report["certificate_sha256"], rc.digest(cert))

    def test_new_evidence_invalidates_the_certificate(self):
        cert = self.build()
        self.write([{"kind": "metric", "evidence": str(self.evidence)},
                    {"kind": "metric", "evidence": str(self.evidence), "extra": 1}])
        with self.assertRaisesRegex(ValueError, "evidence_sha256"):
            rc.verify(cert, self.root, query=query_with(FACTS), binding=binding, checks=green)

    def test_open_prerequisite_fails_closed(self):
        facts = [f for f in FACTS if f != "authenticated_adapter_ready"]
        with self.assertRaisesRegex(ValueError, "EvidenceAdapter"):
            self.build(facts)

    def test_tag_must_bind_the_queried_source_and_image(self):
        with self.assertRaisesRegex(ValueError, "tagged source"):
            self.build(binding=lambda tag: binding(tag, source="f" * 40))
        with self.assertRaisesRegex(ValueError, "measured source and image"):
            self.build(binding=lambda tag: {**binding(tag), "identity": None})

    def test_check_runs_must_all_pass(self):
        for runs in ([], [("tests", "completed", "failure")], [("tests", "in_progress", None)]):
            with self.assertRaisesRegex(ValueError, "check runs"):
                self.build(checks=lambda sha, runs=runs: runs)

    def test_check_runs_reads_the_public_api(self):
        seen = []

        def fetch(url):
            seen.append(url)
            return {"check_runs": [{"name": "b", "status": "completed", "conclusion": None},
                                   {"name": "a", "status": "completed", "conclusion": "success"}]}
        runs = rc.check_runs(TARGET, fetch=fetch)
        self.assertEqual(runs, [("a", "completed", "success"), ("b", "completed", None)])
        self.assertIn(TARGET, seen[0])


class EvidenceAdapter(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.evidence = self.root / "report.json"
        self.evidence.write_text("{}")

    def tearDown(self):
        self.dir.cleanup()

    def write(self, records):
        (self.root / "current.json").write_text(json.dumps({"records": records}))

    def test_adapter_check_passes_on_complete_locatable_evidence(self):
        self.write([{"kind": "metric", "evidence": str(self.evidence)},
                    {"kind": "fact", "name": "tag_noise_calibrated", "verified": True,
                     "evidence": "described in the calibration document"}])
        report = rc.adapter(self.root, query=query_with(FACTS))
        self.assertTrue(report["verified"])
        self.assertEqual((report["records"], report["evidence_files"]), (2, 1))
        self.assertEqual(report["source"], SRC)

    def test_missing_evidence_file_fails_closed(self):
        self.write([{"kind": "resolution", "evidence": str(self.root / "gone.json")}])
        with self.assertRaisesRegex(ValueError, "evidence files missing"):
            rc.adapter(self.root, query=query_with(FACTS))

    def test_nondeterministic_query_fails_closed(self):
        self.write([{"kind": "metric", "evidence": str(self.evidence)}])
        calls = []

        def query(*args):
            calls.append(1)
            return query_with(FACTS if len(calls) == 1 else ())(*args)
        with self.assertRaisesRegex(ValueError, "deterministic"):
            rc.adapter(self.root, query=query)


if __name__ == "__main__":
    unittest.main()
