import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmarks import retained_artifacts as r
from benchmarks.auto_terminal_retire import (
    apply_rows,
    audit,
    main,
    receipt_summary,
    _receipt_index,
    write_manifest,
)


def seal(arm, source):
    r.seal_terminal_evidence(arm, {"failure": {"error": "x"}}, source)


def junk(arm, name="junk.tmp"):
    path = arm / "scratch" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("junk\n")
    return path


def binding_ok(folder, store):
    return ("evidence", {"receipt": "0" * 64}, "cid", None)


class AutoTerminalRetireAuditTests(unittest.TestCase):
    def test_sealed_no_reclaim_and_missing_terminal_evidence(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "outputs"
            root.mkdir(parents=True)
            arm = root / "tool-PX-R001"
            arm.mkdir()
            seal(arm, {"receipt": "a" * 64})
            bad = root / "tool-PX-R002"
            (bad / "scratch").mkdir(parents=True)
            (bad / "scratch" / "junk.tmp").write_text("junk\n")

            rows = audit(root, shared_root=store, binding=binding_ok)
            by = {row["path"]: row for row in rows}
            self.assertEqual(by[str(arm)]["status"], "sealed_no_reclaim")
            self.assertEqual(by[str(arm)]["planned_files"], 0)
            self.assertEqual(by[str(arm)]["schema"], r.RECEIPT_SCHEMA)
            self.assertTrue(by[str(arm)]["sealed"])
            self.assertEqual(by[str(bad)]["status"], "missing_terminal_evidence")
            self.assertTrue((bad / "scratch" / "junk.tmp").exists())

            manifest_path = Path(td) / "manifest.json"
            log_path = Path(td) / "audit.jsonl"
            manifest = write_manifest(rows, root=root, manifest_path=manifest_path,
                                      audit_log_path=log_path)
            self.assertEqual(manifest["schema"],
                             "ivanka.auto-terminal-retire.manifest.v1")
            self.assertTrue(manifest["rollback_safe"])
            self.assertEqual(manifest["summary"]["sealed_no_reclaim"], 1)
            self.assertEqual(manifest["summary"]["missing_terminal_evidence"], 1)

    def test_sealed_reclaimable_reports_planned_bytes_only(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "outputs"
            arm = root / "tool-PX-R003"
            (arm / "scratch").mkdir(parents=True)
            (arm / "conseq.csv").write_text("ok\n")
            path = junk(arm)
            seal(arm, {"receipt": "b" * 64})
            rows = audit(root, shared_root=store, binding=binding_ok)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "sealed_reclaimable")
            self.assertGreater(row["planned_files"], 0)
            self.assertIn(str(path), row["planned_paths"])
            # Dry-run: nothing deleted.
            self.assertTrue(path.exists())

    def test_sealed_reclaimable_requires_canonical_binding(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "misc"
            arm = root / "arm"
            path = junk(arm)
            seal(arm, {"receipt": "c" * 64})
            rows = audit(root, shared_root=store)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "sealed_unbound")
            self.assertTrue(path.exists())

    def test_plan_only_remap_exclusion_never_eligible(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "remap"
            external = Path(td) / "external-r001-attempt"
            external.mkdir()
            (external / "conseq.csv").write_text("ACGT\n")
            (root / "receipts").mkdir(parents=True)
            attempt_id = "remap-R001-20261129T083800Z-remap015ycf"
            (root / "receipts" / "R001.json").write_text(json.dumps({
                "schema": "ivanka.remap-diagnostic.receipt.v1",
                "alias": "R001", "attempt_id": attempt_id,
                "outputs": {"final_max_path_retained":
                            str(external / "conseq.csv")}}))
            stub = root / "attempts" / "remap015ycf"
            stub.mkdir(parents=True)
            (stub / "plan.json").write_text(json.dumps({
                "schema": "ivanka.remap-diagnostic.plan.v1",
                "alias": "R001", "attempt_id": attempt_id,
                "executed": False}))
            path = junk(stub)

            def never(_folder, _store):
                raise AssertionError("plan-only stub must never be bound")

            rows = audit(root, shared_root=store, binding=never)
            row = next(x for x in rows if x["path"] == str(stub))
            self.assertEqual(row["status"], "historical_exclusion_plan_only")
            self.assertTrue(path.exists())
            summary = receipt_summary(rows, _receipt_index(root))
            self.assertEqual(summary["unmatched"], [attempt_id])

    def test_unsealed_attempt_never_retired(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "remap"
            arm = root / "attempts" / "H001"
            path = junk(arm)
            (arm / "receipt.json").write_text(json.dumps(
                {"attempt_id": "H001-attempt", "alias": "H001"}))
            (arm / "retention.json").write_text(json.dumps({"retained": True}))
            rows = audit(root, shared_root=store, binding=binding_ok)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "missing_terminal_evidence")
            self.assertGreater(row["planned_files"], 0)
            self.assertTrue(path.exists())

    def test_unindexed_and_ambiguous_receipts_refused(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "remap"
            (root / "receipts").mkdir(parents=True)
            unindexed = root / "attempts" / "A"
            junk(unindexed)
            (unindexed / "receipt.json").write_text(json.dumps(
                {"attempt_id": "not-indexed"}))
            ambiguous = root / "attempts" / "B"
            junk(ambiguous)
            (ambiguous / "receipt.json").write_text(json.dumps(
                {"attempt_id": "twice"}))
            for name in ("one.json", "two.json"):
                (root / "receipts" / name).write_text(json.dumps(
                    {"attempt_id": "twice"}))
            rows = audit(root, shared_root=store, binding=binding_ok)
            by = {row["path"]: row for row in rows}
            self.assertEqual(by[str(unindexed)]["status"],
                             "missing_terminal_evidence")
            self.assertFalse(by[str(unindexed)]["canonical_receipt_indexed"])
            self.assertEqual(by[str(ambiguous)]["status"], "receipt_ambiguous")
            self.assertTrue((ambiguous / "scratch" / "junk.tmp").exists())

    def test_sealed_receipt_unmatched_never_eligible(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "remap"
            (root / "receipts").mkdir(parents=True)
            (root / "receipts" / "other.json").write_text(json.dumps(
                {"attempt_id": "someone-else"}))
            arm = root / "attempts" / "sealed"
            path = junk(arm)
            (arm / "receipt.json").write_text(json.dumps(
                {"attempt_id": "not-indexed"}))
            seal(arm, {"receipt": "9" * 64})

            def never(_folder, _store):
                raise AssertionError("unmatched receipt must never be bound")

            rows = audit(root, shared_root=store, binding=never)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "sealed_receipt_unmatched")
            self.assertTrue(path.exists())

    def test_apply_is_explicit_manifest_first_and_idempotent(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "remap"
            arm = root / "attempts" / "arm"
            path = junk(arm)
            seal(arm, {"receipt": "d" * 64})
            manifest = Path(td) / "manifest.json"
            log = Path(td) / "audit.jsonl"
            retired = []

            def retire(folder, _store, apply):
                self.assertTrue(apply)
                pending = json.loads(manifest.read_text())
                self.assertEqual(pending["mode"], "apply-pending")
                entry = next(x for x in pending["entries"]
                             if x["path"] == str(folder))
                self.assertIn(str(path), entry["planned_paths"])
                retired.append(str(folder))
                for planned in entry["planned_paths"]:
                    Path(planned).unlink()
                return {"path": str(folder), "status": "cleaned"}

            rows = audit(root, shared_root=store, binding=binding_ok)
            self.assertEqual(rows[0]["status"], "sealed_reclaimable")
            result = apply_rows(rows, root=root, shared_root=store,
                                manifest_path=manifest, audit_log_path=log,
                                retire=retire)
            self.assertEqual(retired, [str(arm)])
            self.assertEqual(result["mode"], "apply")
            self.assertEqual(result["results"][str(arm)]["status"], "cleaned")
            self.assertFalse(path.exists())

            # Idempotent: a second pass has nothing reclaimable to retire.
            again = audit(root, shared_root=store, binding=binding_ok)
            self.assertEqual(again[0]["status"], "sealed_no_reclaim")
            second = apply_rows(again, root=root, shared_root=store,
                                manifest_path=manifest, audit_log_path=log,
                                retire=retire)
            self.assertEqual(retired, [str(arm)])
            self.assertEqual(second["results"], {})

    def test_apply_refuses_manifest_inside_root(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "misc"
            arm = root / "arm"
            junk(arm)
            seal(arm, {"receipt": "e" * 64})
            rows = audit(root, shared_root=store, binding=binding_ok)
            with self.assertRaises(ValueError):
                apply_rows(rows, root=root, shared_root=store,
                           manifest_path=arm / "manifest.json",
                           audit_log_path=Path(td) / "audit.jsonl",
                           retire=lambda *a: None)

    def test_unsafe_roots_refused(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            child = store / "remap"
            child.mkdir(parents=True)
            with self.assertRaises(ValueError):
                audit(Path("/"), shared_root=child)
            with self.assertRaises(ValueError):
                audit(store, shared_root=child)
            with self.assertRaises(ValueError):
                audit(child / "missing", shared_root=child)

    def test_main_defaults_to_dry_run(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "misc"
            arm = root / "arm"
            path = junk(arm)
            seal(arm, {"receipt": "f" * 64})
            manifest = Path(td) / "manifest.json"
            log = Path(td) / "audit.jsonl"
            rc = main([str(root), "--shared-root", str(store),
                       "--manifest", str(manifest), "--audit-log", str(log)])
            self.assertEqual(rc, 0)
            self.assertTrue(path.exists())
            self.assertEqual(json.loads(manifest.read_text())["mode"], "dry-run")


if __name__ == "__main__":
    unittest.main()
