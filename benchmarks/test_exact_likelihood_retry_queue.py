"""Explicit queue registration cannot bypass cache locks or source validation."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_retry_import as imp
from benchmarks.assembler_bench import exact_likelihood_retry_queue as q
from benchmarks.assembler_bench import exact_likelihood_service as s
from benchmarks.test_exact_likelihood_publication import base, proof, report

SNAPSHOT = "a" * 40


class QueueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = e.Cache(self.root / "source")
        self.dst = e.Cache(self.root / "destination")
        self.base = base(uncovered=False)
        self.prior = {**proof(self.base), "status": "budget_exceeded", "value": None,
                      "charged_cells": e.CELL_BUDGET+1}
        self.retry = {**self.prior, "schema": e.RETRY_SCHEMA,
                      "cell_budget": e.RETRY_CELL_BUDGET, "charged_cells": e.CELL_BUDGET+2,
                      "status": "measured", "value": 2., "prior_refusal": self.prior}
        self.src.put(self.base, "covered", self.prior)
        self.src.put(self.base, "covered", self.retry)
        self.dst.put(self.base, "covered", self.prior)
        self.report = report(self.base)
        e.apply(self.report, self.dst)
        self.addCleanup(patch.stopall)
        patch.object(imp.archive_pub, "validate_row").start()

    def register(self):
        return q.register(self.report, SNAPSHOT, e.Cache(self.src.root, readonly=True),
                          e.Cache(self.dst.root, readonly=True))

    def paths(self, pin):
        requests, completed = q.directories(self.dst)
        return requests / (pin + ".json"), completed

    def consume(self, pin, *, report_doc=None, snapshot="b"*40):
        path, completed = self.paths(pin)
        with e.controller_lock(self.dst.root) as token:
            return q.consume_one(report_doc or self.report, snapshot, self.dst,
                                 token, path, completed)

    def test_registration_does_not_import_and_completion_is_idempotent(self):
        before = {p.name: p.read_bytes() for p in self.dst.root.glob("*.json")}
        # A running service owns the destination lock; registration does
        # not attempt to acquire it or write any metric proof.
        with e.controller_lock(self.dst.root):
            pin = self.register()
            self.assertEqual(self.register(), pin)
        self.assertEqual(self.dst.get(self.base, "covered"), self.prior)
        result = self.consume(pin)
        self.assertEqual(result["verified"], 1)
        self.assertEqual(result["imported"], 1)
        self.assertEqual(result["snapshot"], "b"*40)
        self.assertEqual(self.dst.get(self.base, "covered"), self.retry)
        self.assertIsNone(self.consume(pin))
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.dst.root.glob("*.json")})

    def test_missing_or_expired_controller_capability_refused(self):
        pin = self.register()
        path, completed = self.paths(pin)
        with self.assertRaisesRegex(ValueError, "controller lock"):
            q.consume_one(self.report, SNAPSHOT, self.dst, None, path, completed)
        with e.controller_lock(self.src.root) as wrong:
            with self.assertRaisesRegex(ValueError, "controller lock"):
                q.consume_one(self.report, SNAPSHOT, self.dst, wrong, path, completed)
        with e.controller_lock(self.dst.root) as stale:
            pass
        with self.assertRaisesRegex(ValueError, "controller lock"):
            q.consume_one(self.report, SNAPSHOT, self.dst, stale, path, completed)
        self.assertEqual(self.dst.get(self.base, "covered"), self.prior)

    def test_source_lock_and_proof_drift_fail_closed(self):
        pin = self.register()
        with e.controller_lock(self.src.root):
            with self.assertRaises(BlockingIOError):
                self.consume(pin)
        path = self.src.path(self.retry["binding_sha256"], retry=True)
        old = path.read_bytes()
        path.write_bytes(old + b" ")
        with self.assertRaisesRegex(ValueError, "proof set changed"):
            self.consume(pin)
        path.write_bytes(old)
        self.assertEqual(self.dst.get(self.base, "covered"), self.prior)
        self.assertEqual(self.consume(pin)["imported"], 1)

    def test_signed_prior_drift_and_malformed_request_do_not_import(self):
        pin = self.register()
        conflicting = e.Cache(self.root / "conflicting")
        conflicting.put(self.base, "covered", {**self.prior, "charged_cells":e.CELL_BUDGET+3})
        changed = report(self.base)
        e.apply(changed, conflicting)
        with self.assertRaisesRegex(ValueError, "signed exact primary differs"):
            self.consume(pin, report_doc=changed)
        path, completed = self.paths(pin)
        doc = json.loads(path.read_bytes())
        path.write_text(json.dumps({**doc, "source":str(self.root/"other")}))
        with self.assertRaisesRegex(ValueError, "request identity"):
            self.consume(pin)
        self.assertFalse(list(completed.iterdir()))
        self.assertEqual(self.dst.get(self.base, "covered"), self.prior)

    def test_crash_after_append_before_completion_resumes(self):
        pin = self.register()
        with patch.object(q, "append_record", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.consume(pin)
        self.assertEqual(self.dst.get(self.base, "covered"), self.retry)
        self.assertEqual(self.consume(pin)["imported"], 0)

    def test_refused_request_does_not_suppress_other_pending_request(self):
        pin = self.register()
        requests, completed = q.directories(self.dst)
        bad = requests / ("0"*64 + ".json")
        bad.write_text("{}")
        bad.chmod(0o600)
        with e.controller_lock(self.dst.root) as token, contextlib.redirect_stdout(io.StringIO()) as log:
            q.consume_pending(self.report, SNAPSHOT, self.dst, token)
        self.assertIn("EXACT_RETRY_IMPORT_REFUSED", log.getvalue())
        self.assertIn("EXACT_RETRY_IMPORT_COMPLETED", log.getvalue())
        self.assertTrue((completed / (pin+".json")).is_file())
        self.assertFalse((completed / bad.name).exists())

    def test_signed_refresh_consumes_only_opted_in_before_job_selection(self):
        pin = self.register()
        with patch.object(s.branch_data,"Branch") as br, \
                patch.object(s.branch_data,"unpack",return_value={"runs.json":json.dumps(self.report).encode()}), \
                patch.object(s.worker,"jobs", side_effect=lambda *a, **k: [self.dst.get(self.base,"covered")]):
            br.return_value.tip.return_value = "b"*40
            self.assertEqual(s.signed_groups(self.dst)[1], [self.prior])
            with e.controller_lock(self.dst.root) as token:
                self.assertEqual(s.signed_groups(self.dst,retry_import_lock=token)[1], [self.retry])
        self.assertTrue((self.paths(pin)[1]/(pin+".json")).is_file())

    def test_fit_service_never_accepts_fixed_import_queue(self):
        with self.assertRaisesRegex(ValueError, "fixed-prior only"):
            s.run({}, self.root, None, None, None, self.dst.root,
                  fit_abundance=True, accept_retry_imports=True)

    def test_run_passes_lock_only_when_explicitly_enabled(self):
        for enabled in (False, True):
            def groups(store, *, retry_import_lock, enabled=enabled, **kwargs):
                if enabled:
                    e.require_controller_lock(store.root, retry_import_lock)
                else:
                    self.assertIsNone(retry_import_lock)
                with self.assertRaises(BlockingIOError):
                    with e.controller_lock(store.root):
                        self.fail("peer controller entered")
                return SNAPSHOT, []
            with patch.object(s, "signed_groups", side_effect=groups) as read, \
                    contextlib.redirect_stdout(io.StringIO()):
                s.run({}, self.root/"unused", None, None, None, self.dst.root,
                      once=True, accept_retry_imports=enabled)
            read.assert_called_once()

    def test_replaced_lock_inode_and_symlinked_record_refused(self):
        pin = self.register()
        path, completed = self.paths(pin)
        with e.controller_lock(self.dst.root) as token:
            lock = self.dst.root/"scheduler"/"worker.lock"
            lock.rename(lock.with_name("old-lock"))
            lock.touch(mode=0o600)
            with self.assertRaisesRegex(ValueError, "lock identity changed"):
                q.consume_one(self.report, SNAPSHOT, self.dst, token, path, completed)
        raw = path.read_bytes()
        path.unlink()
        alternate = self.root/"request-copy.json"
        alternate.write_bytes(raw)
        alternate.chmod(0o600)
        path.symlink_to(alternate)
        with self.assertRaisesRegex(ValueError, "unsafe retry import record"):
            self.consume(pin)
        self.assertFalse(list(completed.iterdir()))
        self.assertEqual(self.dst.get(self.base, "covered"), self.prior)
