import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks import retained_artifacts as r
from benchmarks.auto_terminal_retire import audit, write_manifest


class AutoTerminalRetireAuditTests(unittest.TestCase):
    def test_sealed_no_reclaim_and_missing_terminal_evidence(self):
        with TemporaryDirectory() as td:
            root = Path(td) / "root"
            root.mkdir()
            # sealed arm with no disposable files -> no reclaim
            arm = root / "outputs" / "tool-PX-R001"
            arm.mkdir(parents=True)
            source = {"receipt": "a" * 64}
            r.seal_terminal_evidence(arm, {"failure": {"error": "x"}}, source)
            # unsealed PX-shaped arm with scratch junk -> missing terminal evidence, not deleted
            bad = root / "outputs" / "tool-PX-R002"
            (bad / "scratch").mkdir(parents=True)
            (bad / "scratch" / "junk.tmp").write_text("junk\n")

            rows = audit(root, shared_root=root)
            by = {row["path"]: row for row in rows}
            self.assertEqual(by[str(arm)]["status"], "sealed_no_reclaim")
            self.assertEqual(by[str(arm)]["planned_files"], 0)
            self.assertEqual(by[str(arm)]["schema"], r.RECEIPT_SCHEMA)
            self.assertTrue(by[str(arm)]["sealed"])
            self.assertEqual(by[str(bad)]["status"], "missing_terminal_evidence")
            # no mutation
            self.assertTrue((bad / "scratch" / "junk.tmp").exists())

            manifest_path = root / "manifest.json"
            log_path = root / "audit.jsonl"
            manifest = write_manifest(rows, root=root, manifest_path=manifest_path,
                                      audit_log_path=log_path)
            self.assertEqual(manifest["schema"], "ivanka.auto-terminal-retire.manifest.v1")
            self.assertTrue(manifest["rollback_safe"])
            self.assertEqual(manifest["summary"]["sealed_no_reclaim"], 1)
            self.assertEqual(manifest["summary"]["missing_terminal_evidence"], 1)

    def test_sealed_reclaimable_reports_planned_bytes_only(self):
        with TemporaryDirectory() as td:
            root = Path(td) / "root"
            arm = root / "outputs" / "tool-PX-R003"
            (arm / "scratch").mkdir(parents=True)
            (arm / "conseq.csv").write_text("ok\n")
            junk = arm / "scratch" / "junk.tmp"
            junk.write_text("junk\n")
            source = {"receipt": "b" * 64}
            r.seal_terminal_evidence(arm, {"failure": {"error": "x"}}, source)
            rows = audit(root, shared_root=root)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "sealed_reclaimable")
            self.assertGreater(row["planned_files"], 0)
            # dry-run: nothing deleted
            self.assertTrue(junk.exists())


if __name__ == "__main__":
    unittest.main()
