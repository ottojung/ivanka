import hashlib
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


def px_receipt_file(receipts, receipt_id, tool, cohort, alias):
    path = receipts / (receipt_id + ".json")
    path.write_text(json.dumps({
        "schema": "ivanka.px.case.receipt.v1", "tool_id": tool,
        "cohort": cohort, "alias": alias, "terminal": True,
        "outcome": "success"}))
    return path


def write_canonical_index(root, entries):
    receipts = root / "receipts"
    receipts.mkdir(parents=True, exist_ok=True)
    (receipts / "index.json").write_text(json.dumps({
        "schema": "ivanka.px.case.receipt-index.v1", "entries": entries}))
    return receipts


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

    def test_main_refuses_manifest_or_log_inside_root(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "misc"
            arm = root / "arm"
            junk(arm)
            seal(arm, {"receipt": "f" * 64})
            outside = Path(td) / "manifest.json"
            with self.assertRaises(SystemExit):
                main([str(root), "--shared-root", str(store),
                      "--manifest", str(root / "manifest.json"),
                      "--audit-log", str(Path(td) / "audit.jsonl")])
            with self.assertRaises(SystemExit):
                main([str(root), "--shared-root", str(store),
                      "--manifest", str(outside),
                      "--audit-log", str(arm / "audit.jsonl")])
            self.assertFalse((root / "manifest.json").exists())
            self.assertFalse((arm / "audit.jsonl").exists())
            self.assertFalse(outside.exists())

    def test_nested_visuals_and_pdf_are_planned_and_retired(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "misc"
            arm = root / "arm"
            scratch = arm / "scratch"
            scratch.mkdir(parents=True)
            (scratch / "junk.tmp").write_text("junk\n")
            nested = arm / "diagnostics" / "deep" / "plots"
            nested.mkdir(parents=True)
            pdf = nested / "figure.pdf"
            png = nested / "figure.png"
            pdf.write_bytes(b"%PDF-1.4\n")
            png.write_bytes(b"\x89PNG\n")
            kept = arm / "nuc.csv"
            kept.write_text("counts\n")
            source = {"image_id": "a" * 64}
            seal(arm, source)

            rows = audit(root, shared_root=store, binding=binding_ok)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "sealed_reclaimable")
            self.assertIn(str(pdf), row["planned_paths"])
            self.assertIn(str(png), row["planned_paths"])

            def retire(folder, _store, apply):
                self.assertTrue(apply)
                report = r.terminal_retire(
                    folder, evidence_path=folder / "terminal_evidence.json",
                    source_hashes=source, container_dead=True,
                    compress_tables=False)
                return {**report, "status": "cleaned"}

            manifest = Path(td) / "manifest.json"
            log = Path(td) / "audit.jsonl"
            result = apply_rows(rows, root=root, shared_root=store,
                                manifest_path=manifest, audit_log_path=log,
                                retire=retire)
            self.assertEqual(result["results"][str(arm)]["status"], "cleaned")
            self.assertFalse(pdf.exists())
            self.assertFalse(png.exists())
            self.assertFalse((scratch / "junk.tmp").exists())
            self.assertTrue(kept.exists())
            self.assertTrue((arm / "terminal_evidence.json").exists())

    def test_apply_refuses_eligible_row_outside_root_before_manifest(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "misc"
            root.mkdir(parents=True)
            outside = Path(td) / "outside-arm"
            outside.mkdir()
            row = {"path": str(outside.resolve()),
                   "status": "sealed_reclaimable"}
            manifest = Path(td) / "manifest.json"
            log = Path(td) / "audit.jsonl"
            with self.assertRaises(ValueError):
                apply_rows([row], root=root, shared_root=store,
                           manifest_path=manifest, audit_log_path=log,
                           retire=lambda *a: self.fail("must not retire"))
            self.assertFalse(manifest.exists())

    def test_apply_records_one_arm_failure_and_continues(self):
        with TemporaryDirectory() as td:
            store = Path(td) / "store"
            root = store / "misc"
            bad = root / "bad"
            good = root / "good"
            bad_junk = junk(bad)
            good_junk = junk(good)
            seal(bad, {"receipt": "1" * 64})
            seal(good, {"receipt": "2" * 64})
            rows = audit(root, shared_root=store, binding=binding_ok)
            self.assertEqual(
                sum(row["status"] == "sealed_reclaimable" for row in rows), 2)
            manifest = Path(td) / "manifest.json"
            log = Path(td) / "audit.jsonl"

            def retire(folder, _store, apply):
                if folder == bad:
                    raise RuntimeError("locked refusal")
                good_junk.unlink()
                return {"path": str(folder), "status": "cleaned"}

            result = apply_rows(rows, root=root, shared_root=store,
                                manifest_path=manifest, audit_log_path=log,
                                retire=retire)
            self.assertEqual(result["results"][str(bad)]["status"], "refused")
            self.assertIn("locked refusal",
                          result["results"][str(bad)]["reason"])
            self.assertEqual(result["results"][str(good)]["status"], "cleaned")
            self.assertTrue(bad_junk.exists())
            self.assertFalse(good_junk.exists())
            self.assertEqual(json.loads(manifest.read_text())["mode"], "apply")

    def test_canonical_index_is_keyed_by_receipt_id_without_attempt_id(self):
        with TemporaryDirectory() as td:
            root = Path(td) / "store"
            receipts = root / "receipts"
            receipts.mkdir(parents=True)
            receipt = px_receipt_file(receipts, "tool-physical-PX-R001",
                                      "tool", "physical", "PX-R001")
            (receipts / "misc.json").write_text(json.dumps(
                {"attempt_id": "legacy-attempt"}))
            write_canonical_index(root, {
                "tool-physical-PX-R001":
                    hashlib.sha256(receipt.read_bytes()).hexdigest()})
            self.assertEqual(_receipt_index(root),
                             {"tool-physical-PX-R001": [str(receipt)]})

    def test_canonical_index_marks_unsealed_px_arm_indexed(self):
        with TemporaryDirectory() as td:
            root = Path(td) / "store"
            arm = root / "outputs" / "tool-PX-R001"
            path = junk(arm)
            receipts = root / "receipts"
            receipts.mkdir(parents=True)
            receipt = px_receipt_file(receipts, "tool-physical-PX-R001",
                                      "tool", "physical", "PX-R001")
            write_canonical_index(root, {
                "tool-physical-PX-R001":
                    hashlib.sha256(receipt.read_bytes()).hexdigest()})
            rows = audit(root, shared_root=root, binding=binding_ok)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "missing_terminal_evidence")
            self.assertEqual(row["receipt_id"], "tool-physical-PX-R001")
            self.assertTrue(row["canonical_receipt_indexed"])
            self.assertTrue(path.exists())
            summary = receipt_summary(rows, _receipt_index(root))
            self.assertEqual(summary["indexed"], 1)
            self.assertEqual(summary["unmatched"], [])

    def test_canonical_index_missing_px_receipt_refuses_sealed_arm(self):
        with TemporaryDirectory() as td:
            root = Path(td) / "store"
            arm = root / "outputs" / "tool-PX-R002"
            path = junk(arm)
            (arm / "conseq.csv").write_text("ok\n")
            seal(arm, {"receipt": "a" * 64})
            write_canonical_index(root, {"tool-physical-PX-R001": "b" * 64})
            calls = []

            def binding(folder, _store):
                calls.append(folder)
                return binding_ok(folder, _store)

            rows = audit(root, shared_root=root, binding=binding)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "sealed_receipt_unmatched")
            self.assertEqual(row["receipt_id"], "tool-physical-PX-R002")
            self.assertEqual(calls, [])
            self.assertTrue(path.exists())

    def test_canonical_indexed_sealed_px_arm_reaches_binding(self):
        with TemporaryDirectory() as td:
            root = Path(td) / "store"
            arm = root / "outputs" / "tool-PX-R003"
            path = junk(arm)
            (arm / "conseq.csv").write_text("ok\n")
            seal(arm, {"receipt": "c" * 64})
            receipts = root / "receipts"
            receipts.mkdir(parents=True)
            receipt = px_receipt_file(receipts, "tool-physical-PX-R003",
                                      "tool", "physical", "PX-R003")
            write_canonical_index(root, {
                "tool-physical-PX-R003":
                    hashlib.sha256(receipt.read_bytes()).hexdigest()})
            rows = audit(root, shared_root=root, binding=binding_ok)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "sealed_reclaimable")
            self.assertEqual(row["receipt_id"], "tool-physical-PX-R003")
            self.assertTrue(row["canonical_binding"])
            self.assertTrue(path.exists())

    def test_invalid_canonical_index_indexes_no_px_arm(self):
        with TemporaryDirectory() as td:
            root = Path(td) / "store"
            arm = root / "outputs" / "tool-PX-R001"
            junk(arm)
            receipts = root / "receipts"
            receipts.mkdir(parents=True)
            (receipts / "index.json").write_text(json.dumps({
                "schema": "bogus", "entries": {"tool-physical-PX-R001": "x"}}))
            self.assertEqual(_receipt_index(root), {})
            rows = audit(root, shared_root=root, binding=binding_ok)
            row = next(x for x in rows if x["path"] == str(arm))
            self.assertEqual(row["status"], "missing_terminal_evidence")
            self.assertEqual(row["receipt_id"], "tool-physical-PX-R001")
            self.assertFalse(row["canonical_receipt_indexed"])


if __name__ == "__main__":
    unittest.main()
