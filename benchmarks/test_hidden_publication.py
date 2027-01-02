"""The hidden cohort publishes through the same readback, keyed and apart."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.assembler_bench import branch_data
from benchmarks.assembler_bench import version_publication as v
from benchmarks.expanded import p0_release_readback as p0rb
from benchmarks.expanded.p1_full464_controller import input_fingerprint
from benchmarks.test_core_campaign_publication import IMAGE, SOURCE, write_campaign

CASE = "physical-canary-B002"
HASHES = {"reads/R1.fastq.gz": "1" * 64, "reads/R2.fastq.gz": "2" * 64}


def cohort(tmp):
    path = Path(tmp) / "hidden-spec.json"
    path.write_text(json.dumps({"cases": {
        "physical-canary-B001": {"reads_dir": "/x", "r1": "a", "r2": "b",
                                 "r1_sha256": "3" * 64, "r2_sha256": "4" * 64},
        CASE: {"reads_dir": "/secret/73097AMIDI-MidHCV_S36", "r1": "73097AMIDI_R1.fastq.gz",
               "r2": "73097AMIDI_R2.fastq.gz", "r1_sha256": "1" * 64, "r2_sha256": "2" * 64}}}))
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


class HiddenPublication(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        self.registry = tmp / "hidden-registry"
        self.spec, self.spec_sha = cohort(tmp)

    def tearDown(self):
        self.tmp.cleanup()

    def campaign(self, **override):
        root = write_campaign(Path(self.tmp.name) / "campaign", [CASE],
                              physical_cohort_sha256=self.spec_sha, **override)
        batch = root / CASE / "result"
        batch.mkdir(parents=True)
        (batch / "summary.json").write_text("{}")
        return root, batch

    def collect(self, root, batch, arm):
        from benchmarks.expanded import p0_physical_evidence as physical
        stem = v.register_hidden_campaign(root, self.spec, registry=self.registry)
        req = json.loads((self.registry / "requests" / (stem + ".json")).read_bytes())
        doc = json.loads((root / "version-source.json").read_bytes())
        row = {"case_id": CASE, "case_hashes": HASHES, "result": arm}
        with patch.object(physical, "read_rows", return_value=[row]), \
                patch.object(physical, "batch_rows",
                             return_value=iter([("B002", input_fingerprint(HASHES), arm)])) as rows, \
                patch.object(p0rb, "verify_seal", return_value="e" * 64) as seal:
            versions = v.hidden_campaign_versions(req, doc, registry=self.registry)
        seal.assert_called_once_with(batch, row, HASHES, IMAGE)
        self.assertEqual(rows.call_args.kwargs["roster"], {"B001", "B002"})
        return versions

    def test_candidate_row_holds_numbers_under_b_alias(self):
        root, batch = self.campaign()
        arm = {"status": "success", "score": 2.5}
        versions = self.collect(root, batch, arm)
        v.validate(versions)
        self.assertEqual(versions[0]["tool"], "ivanka")
        row = versions[0]["cases"][0]
        self.assertEqual((row["canonical_alias"], row["cohort"], row["covered_score"]),
                         ("B002", "hidden", 2.5))
        salt = (self.registry / v.HIDDEN_SALT).read_bytes().strip()
        self.assertEqual(row["input_sha256"], v.keyed(salt, input_fingerprint(HASHES)))
        self.assertNotEqual(row["input_sha256"], input_fingerprint(HASHES))
        self.assertNotIn("73097", json.dumps(versions))

    def test_rival_campaign_publishes_as_its_tool(self):
        root, batch = self.campaign(calibration_rival="spades")
        versions = self.collect(root, batch, {"status": "failed", "score": None})
        self.assertEqual(versions[0]["tool"], "spades")
        self.assertEqual(versions[0]["cases"][0]["outcome"], "failure")

    def test_never_registers_with_the_open_registry(self):
        root, _ = self.campaign()
        with self.assertRaises(ValueError):
            v.register_hidden_campaign(root, self.spec, registry=v.DEFAULT)

    def test_open_and_hidden_rows_never_mix(self):
        hidden = v.version("ivanka", SOURCE, IMAGE)
        hidden["cases"].append(v.case("B001", None, "hidden", "c" * 64,
                                      {"status": "success", "score": 1.0}, "d" * 64))
        v.validate([hidden])
        v.hidden_only([hidden], True)
        with self.assertRaises(ValueError):
            v.hidden_only([hidden], False)
        with self.assertRaises(ValueError):  # a B alias is never an open R row
            bad = v.version("ivanka", SOURCE, IMAGE)
            bad["cases"].append(v.case("B001", None, "real", "c" * 64,
                                       {"status": "success", "score": 1.0}, "d" * 64))
            v.validate([bad])

    def test_hidden_frame_packs_only_the_hidden_inventory(self):
        root, batch = self.campaign()
        versions = self.collect(root, batch, {"status": "success", "score": 2.5})
        ready = self.registry / "ready"
        ready.mkdir()
        stem = next((self.registry / "requests").glob("*.json")).stem
        (ready / (stem + ".json")).write_bytes(v.encode(versions))
        assets = branch_data.unpack(branch_data.hidden_frame(self.registry))
        evidence = json.loads(assets["assembler-evidence.json"])
        self.assertEqual(evidence["image_versions"], versions)
        self.assertEqual({name for name, data in assets.items() if data != b"{}\n"},
                         {"assembler-evidence.json"})

    def test_hidden_publisher_refuses_the_open_branch(self):
        with self.assertRaises(SystemExit):
            branch_data.publish_hidden(["--registry", str(self.registry), "--ref", branch_data.REF,
                                        "--signer", "A" * 40, "--name", "n", "--email", "e@x"])


if __name__ == "__main__":
    unittest.main()
