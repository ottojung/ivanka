import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from scripts import p1_development_resilient_campaign as r


class ResilientCampaignTests(unittest.TestCase):
    def fixture(self, root):
        manifest = root / "manifest.json"
        manifest.write_text(json.dumps({"schema": r.campaign.SCHEMA, "plans": []}))
        return manifest, r.campaign.d.r.sha256(manifest), root / "out"

    def test_success_never_recovers(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest, pin, out = self.fixture(Path(tmp))
            execute, prove = Mock(return_value=0), Mock()
            self.assertEqual(r.run(manifest, pin, out, 5, execute=execute, prove=prove), 0)
            execute.assert_called_once()
            prove.assert_not_called()
            receipt = json.loads(out.with_name("out-resilient.json").read_text())
            self.assertIsNone(receipt["recovery"])
            self.assertFalse(receipt["qualification_claim"])

    def test_no_summary_or_unknown_failure_never_retries(self):
        for summary in (False, True):
            with self.subTest(summary=summary), tempfile.TemporaryDirectory() as tmp:
                manifest, pin, out = self.fixture(Path(tmp))
                def execute(*args, summary=summary, out=out):
                    if summary:
                        out.mkdir()
                        (out / "controller-summary.json").write_text("{}")
                    return 1
                worker = Mock(side_effect=execute)
                prove = Mock(side_effect=ValueError("started attempt"))
                self.assertEqual(r.run(manifest, pin, out, 5, execute=worker, prove=prove), 1)
                worker.assert_called_once()
                self.assertEqual(prove.call_count, int(summary))
                receipt = json.loads(out.with_name("out-resilient.json").read_text())
                self.assertEqual(receipt["recovery"]["status"], "not_proven")

    def test_one_proven_successor_and_no_third_attempt(self):
        for successor_rc in (0, 1):
            with self.subTest(successor_rc=successor_rc), tempfile.TemporaryDirectory() as tmp:
                manifest, pin, out = self.fixture(Path(tmp))
                calls = []
                def execute(path, digest, target, wait, calls=calls, out=out, successor_rc=successor_rc):
                    calls.append((path, digest, target, wait))
                    target.mkdir()
                    (target / "controller-summary.json").write_text("{}")
                    return 1 if target == out else successor_rc
                def prove(path, digest, summary, summary_pin, dest, manifest=manifest, pin=pin):
                    self.assertEqual((path, digest), (manifest, pin))
                    self.assertEqual(summary_pin, r.campaign.d.r.sha256(summary))
                    dest.mkdir()
                    new = dest / "manifest.json"
                    new.write_text('{"schema":"new"}')
                    return {"qualification_claim": False, "prior_manifest_sha256": pin,
                            "prior_summary_sha256": summary_pin,
                            "manifest_sha256": r.campaign.d.r.sha256(new)}
                self.assertEqual(r.run(manifest, pin, out, 5, execute=execute, prove=prove),
                                 successor_rc)
                self.assertEqual(len(calls), 2)
                self.assertEqual(calls[1][2], out.with_name("out-capacity-recovery") / "execution")
                receipt = json.loads(out.with_name("out-resilient.json").read_text())
                self.assertEqual(receipt["recovery"]["returncode"], successor_rc)

    def test_old_output_or_receipt_rejected_before_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest, pin, out = self.fixture(Path(tmp))
            worker = Mock()
            out.with_name("out-resilient.json").touch()
            with self.assertRaisesRegex(ValueError, "fresh canonical"):
                r.run(manifest, pin, out, 5, execute=worker)
            worker.assert_not_called()
