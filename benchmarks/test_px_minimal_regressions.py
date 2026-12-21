"""Small, hermetic PX regressions: scheduling, binding, resume and Intent 018."""
import errno
import fcntl
import json
import os
import runpy
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import exploratory_space
from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_execution as ex
from assembler_bench import px_disk_retry_admission as admission
from assembler_bench import px_remap_dispatch, px_supervisor as sup, remap_guarded_exec as gexec
from assembler_bench import px_ram_semantics as ram, px_retention, remap_runner
from assembler_bench.remap_pilot_controller import RETENTION_SCHEMA


def arm(tool, cohort, alias="R001", image="b" * 64):
    return {"tool_id": tool, "cohort": cohort, "alias": alias,
            "source_commit": "a" * 40, "adapter_commit": "c" * 40,
            "image_sha256": image, "input_sha256": "d" * 64}


class PxMinimalRegressions(unittest.TestCase):
    def test_soap_singleton_recipe_is_exact_native_invocation_only(self):
        launcher = (Path(__file__).resolve().parent.parent / "docs" / "bench"
                    / "px-experimental-recipes" / "soapdenovo2-singleton-kmer"
                    / "soapdenovo-launcher")
        recipe = runpy.run_path(str(launcher))
        command, native = recipe["command"], recipe["NATIVE"]
        original = ["all", "-s", "config path", "-K", "63", "-R", "-o", "graph"]
        self.assertEqual(command(original), [native, *original, "-d", "1"])
        self.assertEqual(original[-1], "graph")
        self.assertEqual(command(["--help"]), [native, "--help"])
        with self.assertRaisesRegex(ValueError, "unexpected frozen"):
            command([*original, "-d", "2"])
        with self.assertRaisesRegex(ValueError, "unexpected frozen"):
            command(["all", "-s", "config", "-K", "31", "-R", "-o", "graph"])

    def test_ingest_preserves_unchanged_published_json_bytes(self):
        from assembler_bench.px_cohort_ingest import _replace_changed_json
        with tempfile.TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "stage.json", Path(tmp) / "runs.json"
            prior = b'{\n  "runs": [{"score": 1}], "published_at": "old"\n}\n'
            dest.write_bytes(prior)
            source.write_text('{"published_at":"old","runs":[{"score":1}]}')
            inode = dest.stat().st_ino
            self.assertFalse(_replace_changed_json(source, dest))
            self.assertEqual(dest.read_bytes(), prior)
            self.assertEqual(dest.stat().st_ino, inode)
            source.write_text('{"published_at":"old","runs":[{"score":true}]}')
            self.assertTrue(_replace_changed_json(source, dest))
            self.assertEqual(dest.read_bytes(), source.read_bytes())
            self.assertFalse(dest.with_suffix(".json.pending").exists())

    def test_snapshot_install_is_bounded_and_preserves_unchanged_bytes(self):
        from assembler_bench import px_cohort_ingest as ingest, run_storage
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            (site / "data").mkdir(parents=True)
            snapshot = site / "data/runs.json"
            document = {"runs": [{"alias": "R001", "score": 1}],
                        "published_at": "old"}
            prior = b'{\n  "runs": [{"alias": "R001", "score": 1}],\n  "published_at": "old"\n}\n'
            snapshot.write_bytes(prior)
            digest = run_storage.canonical_sha256(document)
            with patch.object(run_storage, "read_bytes",
                              side_effect=AssertionError("materialized")), \
                 patch.object(run_storage.json, "dumps",
                              side_effect=AssertionError("materialized")):
                self.assertFalse(ingest._install_snapshot(site, document, digest))
                self.assertEqual(snapshot.read_bytes(), prior)
                changed = {**document, "published_at": "new"}
                self.assertTrue(ingest._install_snapshot(site, changed, digest))
            self.assertEqual(run_storage.read(site), changed)
            self.assertEqual([p.name for p in (site / "data").iterdir()],
                             ["runs.json"])
            # The install keeps the checkout's current representation.
            run_storage.migrate(site)
            second = {**changed, "published_at": "newer"}
            self.assertTrue(ingest._install_snapshot(
                site, second, run_storage.canonical_sha256(changed)))
            self.assertEqual(run_storage.read(site), second)
            self.assertFalse((site / "data/runs.json").exists())

    def test_publish_stages_without_a_full_copy_and_reuses_staged_snapshot(self):
        from assembler_bench import px_cohort_ingest as ingest, run_storage, site_build
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            (site / "data").mkdir(parents=True)
            evidence = {"schema": "evidence"}
            report = {"runs": [{"id": "run", "expected_sample_count": 0,
                                "tools": []}], "published_at": "old"}
            (site / "data/assembler-evidence.json").write_text(
                json.dumps(evidence))
            (site / "data/mapping-diagnostics.json").write_text("{}")
            run_storage.write_json(site, report)
            staged_paths = []

            def stage(source, staged):
                self.assertEqual(source, site)
                (staged / "data").mkdir(parents=True)
                (staged / "data/assembler-evidence.json").write_text(
                    json.dumps(evidence))
                (staged / "data/mapping-diagnostics.json").write_text("{}")
                run_storage.write_json(staged, report)
                staged_paths.append(staged)

            with patch.object(ingest, "_load", return_value=evidence), \
                 patch.object(run_storage, "read", return_value=report), \
                 patch.object(ingest, "ingest",
                              return_value=(evidence, report, [], [])), \
                 patch.object(ingest, "validate_publication"), \
                 patch.object(site_build, "validate_public_site"), \
                 patch.object(ingest, "_stage_site", side_effect=stage), \
                 patch.object(ingest, "_install_snapshot",
                              return_value=False) as install:
                ingest.publish(site, Path(tmp) / "root", Path(tmp) / "real")
            install.assert_called_once()
            self.assertIs(install.call_args.args[1], report)
            self.assertEqual(install.call_args.kwargs["staged"],
                             staged_paths[0])
            self.assertFalse(install.call_args.kwargs["changed"])

    def test_stage_site_shares_files_and_never_mutates_source(self):
        from assembler_bench import px_cohort_ingest as ingest, run_storage
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            (site / "data").mkdir(parents=True)
            (site / "index.html").write_text("frontend")
            snapshot = site / "data/runs.json"
            snapshot.write_text('{"runs":[{"score":1}]}\n')
            staged = Path(tmp) / "staged"
            ingest._stage_site(site, staged)
            self.assertEqual((staged / "data/runs.json").read_text(),
                             snapshot.read_text())
            # A hard link shares the inode; the publication writer replaces
            # the staged name atomically instead of editing through it.
            self.assertEqual((staged / "data/runs.json").stat().st_ino,
                             snapshot.stat().st_ino)
            run_storage.write_json_file(staged / "data/runs.json",
                                        {"runs": [{"score": 2}]})
            self.assertEqual(snapshot.read_text(), '{"runs":[{"score":1}]}\n')

    def test_stage_site_falls_back_when_links_are_unavailable(self):
        from assembler_bench import px_cohort_ingest as ingest
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            (site / "data").mkdir(parents=True)
            snapshot = site / "data/runs.json"
            snapshot.write_text("snapshot")
            staged = Path(tmp) / "staged"
            with patch.object(ingest.os, "link",
                              side_effect=OSError(18, "cross-device")):
                ingest._stage_site(site, staged)
            self.assertEqual((staged / "data/runs.json").read_text(),
                             "snapshot")
            self.assertNotEqual((staged / "data/runs.json").stat().st_ino,
                                snapshot.stat().st_ino)

    def test_snapshot_install_reuses_staged_bytes_without_reserializing(self):
        from assembler_bench import px_cohort_ingest as ingest, run_storage
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            (site / "data").mkdir(parents=True)
            target = site / "data/runs.json"
            target.write_text('{"runs":[]}\n')
            staged = Path(tmp) / "staged"
            (staged / "data").mkdir(parents=True)
            source = staged / "data/runs.json"
            payload = '{"runs":[{"alias":"R001"}]}\n'
            source.write_text(payload)
            document = {"runs": [{"alias": "R001"}]}
            with patch.object(run_storage, "canonical_sha256",
                              side_effect=AssertionError("reserialized")), \
                 patch.object(run_storage, "write_json",
                              side_effect=AssertionError("reserialized")):
                self.assertTrue(ingest._install_snapshot(
                    site, document, "old", staged=staged, changed=True))
            self.assertEqual(target.read_text(), payload)
            self.assertFalse(ingest._install_snapshot(
                site, document, "old", staged=staged, changed=False))
            self.assertEqual(target.read_text(), payload)

    def test_ingest_asset_install_does_not_serialize_snapshots(self):
        from assembler_bench import px_cohort_ingest as ingest
        with tempfile.TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "stage.json", Path(tmp) / "runs.json"
            dest.write_text('{\n  "runs": [{"score": 1}]\n}\n')
            source.write_text('{"runs":[{"score":1}]}')
            with patch.object(ingest.json, "dumps",
                              side_effect=AssertionError("snapshot serialized")):
                self.assertFalse(ingest._replace_changed_json(source, dest))
            source.write_text('{"runs":[{"score":2}]}')
            with patch.object(ingest.json, "dumps",
                              side_effect=AssertionError("snapshot serialized")):
                self.assertTrue(ingest._replace_changed_json(source, dest))
            self.assertEqual(dest.read_text(), '{"runs":[{"score":2}]}')

    def test_ingest_asset_install_streams_verified_asset(self):
        from assembler_bench import px_cohort_ingest as ingest
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "stage.json", Path(tmp) / "runs.json"
            dest.write_text('{"runs": [{"score": 1}]}')
            source.write_text('{"runs": [{"score": 2}]}')
            real = Path.read_bytes
            seen = []

            def counted(path):
                seen.append(path)
                return real(path)

            with patch.object(Path, "read_bytes", counted):
                self.assertTrue(ingest._replace_changed_json(source, dest))
            self.assertEqual(seen.count(source), 1)
            self.assertEqual(dest.read_text(), source.read_text())
            self.assertFalse(dest.with_suffix(".json.pending").exists())

    def test_ingest_does_not_json_roundtrip_full_snapshots(self):
        from assembler_bench import px_cohort_ingest as ingest
        from assembler_bench.public_view import EVIDENCE_SCHEMA
        evidence = {"schema": EVIDENCE_SCHEMA,
                    "cohorts": {"real": {"assemblers": ["ivanka"]}},
                    "assemblers": [
                        {"id": "ivanka", "name": "Ivanka", "cases": []}]}
        report = {"runs": [{"cohort": "real", "tools": [],
                            "expected_sample_count": 1, "samples": [
                                {"alias": "R001",
                                 "score": {"ivanka": None}}]}],
                  "published_at": "old"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            (root / "receipts").mkdir(parents=True)
            registry = Path(tmp) / "registry.json"
            registry.write_text(json.dumps({
                "schema": "ivanka.exploratory.assemblers.v1",
                "candidates": [], "adapter_branch_commits": {}}))
            handoff = Path(tmp) / "handoff"
            handoff.mkdir()
            real_dumps = json.dumps
            serialized = []

            def guarded(value, *args, **kwargs):
                if value is evidence:
                    serialized.append("evidence")
                if value is report:
                    serialized.append("report")
                return real_dumps(value, *args, **kwargs)

            with patch.object(ingest, "_publication_receipts",
                              return_value=({}, {})), \
                 patch.object(ingest.json, "dumps", side_effect=guarded):
                result, merged, added, joined = ingest.ingest(
                    report, evidence, root, Path(tmp) / "real",
                    registry_path=registry, handoff_dir=handoff)
        self.assertEqual(serialized, [])
        self.assertEqual(evidence["assemblers"][0]["cases"], [])
        self.assertEqual(report["published_at"], "old")
        self.assertEqual(added, [])
        self.assertIn("runs", merged)
        self.assertEqual(result["assemblers"][0]["id"], "ivanka")

    def test_reconcile_case_supersedes_without_json_roundtrip(self):
        from assembler_bench import px_cohort_ingest as ingest
        existing = {"cohort": "synthetic", "canonical_alias": "H001",
                    "score": 1,
                    "diagnostics": {"depth": [1, 2, {"ok": True}]}}
        case = {"cohort": "synthetic", "canonical_alias": "H001", "score": 2}
        expected = [json.loads(json.dumps(existing))]
        cases = [existing]
        with patch.object(ingest, "_authorized_supersession",
                          return_value=True), \
             patch.object(ingest.json, "dumps",
                          side_effect=AssertionError("case row round-tripped")):
            self.assertTrue(ingest.reconcile_case(
                cases, case, Path("/nonexistent"), {}))
        self.assertEqual(cases[0]["score"], 2)
        self.assertEqual(cases[0]["superseded"], expected)
        self.assertIsNot(cases[0]["superseded"][0], existing)

    def test_identity_asset_is_written_without_materialized_string(self):
        from assembler_bench import container_image_identity
        from assembler_bench import px_cohort_ingest as ingest
        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / "site"
            (staged / "data").mkdir(parents=True)
            target = staged / "data/container-image-ids.json"
            target.write_text('{"identities": {}}\n')
            preflight = Path(tmp) / "preflight.json"
            preflight.write_text('{"images": []}\n')
            registry = Path(tmp) / "registry.json"
            registry.write_text("{}")
            receipts = Path(tmp) / "receipts"
            receipts.mkdir()
            updated = {"identities": {"ivanka": "a" * 64}, "schema": "x"}
            expected = (json.dumps(updated, sort_keys=True,
                                   separators=(",", ":")) + "\n").encode()
            with patch.object(container_image_identity, "refresh",
                              return_value=updated), \
                 patch.object(ingest.json, "dumps",
                              side_effect=AssertionError("materialized")):
                count = ingest.stage_identity_asset(
                    staged, registry_path=registry,
                    preflight_path=preflight, receipts_dir=receipts,
                    measured=set())
            self.assertEqual(count, 1)
            self.assertEqual(target.read_bytes(), expected)

    def test_aggregate_catchup_serves_laggard_first(self):
        plan = {"tools": ["minia", "skesa"],
                "expected_counts": {"physical": 2, "synthetic": 2}}
        pending = ([arm("skesa", c, str(i)) for c in sched.COHORTS for i in range(2)]
                   + [arm("minia", c, str(i)) for c in sched.COHORTS for i in range(1)])
        order = list(sup.balanced_pending(plan, pending))
        self.assertEqual(len(order), len(pending))
        self.assertEqual({x["tool_id"] for x in order}, {"minia", "skesa"})
        self.assertEqual(order[0]["tool_id"], "skesa")

    def test_replacement_catchup_does_not_starve_next_laggard(self):
        plan = {"tools": ["savage-denovo", "micall-remap", "skesa"],
                "expected_counts": {"physical": 10, "synthetic": 10}}
        pending = []
        for tool, already in (("savage-denovo", 0), ("micall-remap", 3), ("skesa", 8)):
            for cohort in sched.COHORTS:
                pending.extend(arm(tool, cohort, str(i)) for i in range(already, 10))
        first = list(sup.balanced_pending(plan, pending))[:4]
        self.assertEqual(sum(a["tool_id"] == "savage-denovo" for a in first), 3)
        self.assertEqual(sum(a["tool_id"] == "micall-remap" for a in first), 1)
        self.assertNotIn("skesa", {a["tool_id"] for a in first})

    def test_savage_has_no_special_tie_preference_before_p3(self):
        plan = {"tools": ["skesa", "savage-denovo"],
                "expected_counts": {"physical": 2, "synthetic": 2}}
        pending = [arm(tool, cohort, str(i))
                   for tool in plan["tools"] for cohort in sched.COHORTS
                   for i in range(2)]
        order = list(sup.balanced_pending(plan, pending))
        self.assertEqual(order[0]["tool_id"], "skesa")
        self.assertEqual(sum(a["tool_id"] == "savage-denovo" for a in order), 4)

    def test_tie_order_is_invariant_under_assembler_renaming(self):
        for names in (("ordinary", "micall-remap", "unicycler"),
                      ("unicycler", "ordinary", "micall-remap"),
                      ("micall-remap", "unicycler", "ordinary")):
            plan = {"tools": list(names),
                    "expected_counts": {"physical": 2, "synthetic": 2}}
            pending = [arm(t, c, str(i)) for t in names
                       for c in sched.COHORTS for i in range(2)]
            order = [names.index(a["tool_id"])
                     for a in sup.balanced_pending(plan, pending)]
            if names[0] == "ordinary":
                expected = order
            else:
                self.assertEqual(order, expected)

    def test_deferred_peer_does_not_block_other_tools(self):
        for deferred_tool, peer in (("micall-remap", "skesa"),
                                    ("skesa", "micall-remap")):
            deferred = arm(deferred_tool, "physical")
            runnable = arm(peer, "physical")
            pending = sup._Pending([deferred, runnable])
            pending.dispatch_state = {"feedback": (deferred, "deferred")}
            stream = sup.balanced_pending(
                {"tools": [deferred_tool, peer]}, pending)
            self.assertIs(next(stream), runnable)
            pending.dispatch_state["feedback"] = (runnable, None)
            self.assertIs(next(stream), deferred)
            pending.dispatch_state["feedback"] = (deferred, "deferred")
            self.assertEqual(list(stream), [])

    def test_all_deferred_returns_without_busy_loop(self):
        pending = sup._Pending([arm("skesa", "physical"),
                                arm("micall-remap", "physical")])
        pending.dispatch_state = {}
        stream = sup.balanced_pending({"tools": ["skesa", "micall-remap"]},
                                      pending)
        for _ in range(2):
            a = next(stream)
            pending.dispatch_state["feedback"] = (a, "deferred")
        self.assertEqual(list(stream), [])

    def test_concurrent_receipt_index_updates_and_duplicate_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            arms = [arm("skesa", "physical", f"PX-R{i:03d}")
                    for i in range(1, 25)]
            def record(a):
                return sched.record_outcome(
                    root, a, None, "failure", failure_reason="no_contigs")
            with ThreadPoolExecutor(max_workers=8) as pool:
                outcomes = list(pool.map(record, arms))
            self.assertEqual(len(outcomes), 24)
            self.assertEqual(len(sched._load_index(root)), 24)
            for a in arms:
                self.assertEqual(sched.verify_receipt(root, a)["outcome"], "failure")
            def duplicate(a):
                try:
                    record(a)
                    return True
                except ValueError:
                    return False
            new = arm("skesa", "physical", "PX-R025")
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(duplicate, [new] * 4))
            self.assertEqual(results.count(True), 1)
            self.assertEqual(len(sched._load_index(root)), 25)

    def test_legacy_receipt_reads_do_not_create_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(sched.verify_receipt(root, arm("skesa", "physical")))
            self.assertFalse((root / ".receipt-index.lock").exists())

    def test_per_case_remap_binding_rejects_wrong_alias(self):
        case = arm(sched.REMAP_TOOL_ID, "physical", "R002", remap_runner.IMAGE_ID)
        case.update(manifest_sha256="e" * 64)
        inputs = {
            "canonical_manifest_sha256": case["manifest_sha256"],
            "read_sha256": case["input_sha256"],
            "original_input_binding": {
                "alias": "R002", "cohort": "real", "source_verified": True,
                "original_manifest_sha256": gexec.ORIGINAL_MANIFEST_SHA256,
                "read_sha256": case["input_sha256"],
            },
        }
        receipt = {
            "schema": remap_runner.RECEIPT_SCHEMA, "alias": "R002",
            "cohort": "real", "status": "measured",
            "qualification_claim": "NONE", "de_novo": False,
            "inputs": inputs,
            "image": {"id": remap_runner.IMAGE_ID,
                      "digest": remap_runner.IMAGE_DIGEST},
            "source": {"commit": case["source_commit"]},
        }
        receipt["receipt_sha256"] = remap_runner.digest(receipt)
        self.assertIsNotNone(sched.verify_remap_receipt_data(receipt, case))
        inputs["original_input_binding"]["alias"] = "H001"
        receipt["receipt_sha256"] = remap_runner.digest(receipt)
        self.assertIsNone(sched.verify_remap_receipt_data(receipt, case))

    def test_remap_retirement_requires_bound_terminal_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm(sched.REMAP_TOOL_ID, "physical", "R002", remap_runner.IMAGE_ID)
            case["manifest_sha256"] = "e" * 64
            run_id = "remap-real-20261130t000000z-pxremap-r002-01234567"
            attempt = root / "remap" / "attempts" / ("R002-20261130T000000Z-" + run_id)
            scratch = attempt / "scratch"
            scratch.mkdir(parents=True)
            (scratch / "temp.sam").write_text("disposable")
            (scratch / "nuc.csv").write_text("retained table")
            final = attempt / "conseq.csv"
            final.write_text("consensus")
            logs = attempt / "logs"
            logs.mkdir()
            log = logs / "launcher.stderr.log"
            log.write_text("observed execution")
            cid = "f" * 64
            guard = {"bound_cid": cid, "observation_ended": True,
                     "teardown": {"cid": cid, "container_removed": True,
                                  "fresh_absence_check": True},
                     "unmount_proof": {"pilot_container_id": cid,
                                       "unmount_verified": True,
                                       "fresh_absence_check": True}}
            score_metadata = {"method": "physical", "qualification_claim": "NONE"}
            score_path = attempt / "posthoc-score.json"
            score_path.write_text(json.dumps(dict(score_metadata, score=10.0)))
            receipt = {
                "schema": remap_runner.RECEIPT_SCHEMA, "alias": "R002",
                "run_id": run_id, "cohort": "real", "status": "measured",
                "qualification_claim": "NONE", "de_novo": False,
                "inputs": {"canonical_manifest_sha256": case["manifest_sha256"],
                           "read_sha256": case["input_sha256"]},
                "image": {"id": remap_runner.IMAGE_ID, "digest": remap_runner.IMAGE_DIGEST},
                "source": {"commit": case["source_commit"]},
                "guard_receipt": guard,
                "resource": {"bound_cid": cid, "observation_ended": True,
                             "guard_receipt": guard, "samples": 2, "peak_rss_bytes": 1024,
                             ram.METHOD_KEY: ram.COMPARABLE_METHOD,
                             ram.VERSION_KEY: ram.COMPARABLE_METHOD_VERSION,
                             ram.SCOPE_KEY: ram.COMPARABLE_SCOPE},
                "score": 10.0,
                "outputs": {"conseq_csv_sha256": sched.sha256_file(final),
                            "final_max_path_retained": str(final),
                            "posthoc_scoring": score_metadata},
            }
            receipt["receipt_sha256"] = remap_runner.digest(receipt)
            blob = json.dumps(receipt).encode()
            original = attempt / "receipt.json"
            original.write_bytes(blob)
            sched.publish_immutable_remap_receipt(root, "R002", blob)
            manifest = attempt / "retention.json"
            manifest.write_text(json.dumps({
                "schema": RETENTION_SCHEMA, "attempt_dir": str(attempt),
                "receipt_sha256": sched.sha256_file(original),
                "retained": True, "logs": {log.name: sched.sha256_file(log)},
                "missing_logs": {}, "log_integrity_failure": {}}))
            retire = lambda: px_retention.retire_published_remap(root, case, attempt, receipt)
            with patch.object(px_retention, "_observed_dead", return_value=False):
                self.assertIsNone(retire())
                self.assertTrue(scratch.is_dir())
            with patch.object(px_retention, "_observed_dead", return_value=True):
                with (root / ".global-worker.lock").open("a+") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX)
                    self.assertIsNone(retire())
                self.assertTrue(scratch.is_dir())
                log.write_text("changed")
                self.assertIsNone(retire())
                self.assertTrue(scratch.is_dir())
                log.write_text("observed execution")
                score_path.write_text(json.dumps(dict(score_metadata, score=11.0)))
                self.assertIsNone(retire())
                self.assertTrue(scratch.is_dir())
                score_path.write_text(json.dumps(dict(score_metadata, score=10.0)))
                final.write_text("changed")
                with self.assertRaisesRegex(ValueError, "evidence changed"):
                    retire()
                self.assertTrue(scratch.is_dir())
                final.write_text("consensus")
                self.assertTrue(retire()["retired"])
                self.assertFalse(retire()["retired"])
            self.assertFalse(scratch.exists())
            self.assertEqual(final.read_text(), "consensus")
            self.assertEqual((attempt / "nuc.csv").read_text(), "retained table")
            self.assertEqual(original.read_bytes(), blob)
            self.assertEqual(sched.remap_receipt_path(root, "R002").read_bytes(), blob)
            self.assertEqual(log.read_text(), "observed execution")

    def test_empty_final_max_scores_every_abundant_truth(self):
        from assembler_bench.px_posthoc import PxScorer
        from assembler_bench.remap_pilot_controller import _score_synthetic

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            truth = root / "haplotypes.fasta"
            truth.write_text(">a\nACGT\n>b\nACGA\n>c\nACGG\n")
            digest = sched.sha256_file(truth)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "hidden_truth_file": "hidden-truth/haplotypes.fasta",
                "sha256": {"hidden-truth/haplotypes.fasta": digest},
                "score_model_revision": 2, "nominal_fractions": [0.7, 0.2, 0.1],
            }))
            final = root / "conseq.csv"
            final.write_text("consensus-percent-cutoff,sequence\n")
            output_sha = sched.sha256_file(final)
            scorer = PxScorer(synthetic_manifest=manifest, synthetic_truth=truth)
            px = scorer.score(alias="PX-H001", cohort="synthetic",
                              output_sha256=output_sha, output_dir=root,
                              receipt={"output_sha256": output_sha,
                                       "runner_receipt_sha256": "a" * 64})
            remap = _score_synthetic(root, truth_manifest=manifest, truth_fasta=truth,
                                    expected_truth_sha256=digest)
            self.assertEqual((px["score"], remap["score"]), (0.0, 0.0))
            self.assertEqual(px["synthetic_abundant_truth_count"], 2)
            self.assertEqual(remap["reference_count"], 2)
            self.assertEqual(remap["multitruth"]["truth_count"], 2)
            self.assertTrue(remap["multitruth"]["all_abundant_truths_scored"])
            self.assertEqual({v["score"] for v in remap["multitruth"]["per_truth"].values()},
                             {0.0})

    def test_retry_archive_waits_for_owned_resource_to_be_absent(self):
        from assembler_bench.px_execution import classify
        from fail_closed_guard import lease, store

        reason = "teardown_unverified"
        self.assertEqual(classify({"status": "killed", "reason": reason}), reason)
        self.assertEqual(classify({"status": "failed", "reason": "wall_limit"}),
                         "wall_limit")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("minia", "physical", "PX-R001")
            receipt = sched.record_outcome(root, case, None, "failure",
                                           failure_reason=reason)
            self.assertTrue(px_retention.is_infrastructure(receipt))
            self.assertEqual(sched.resume({"pending": [case]}, root), [case])
            worker = object.__new__(sup.BackgroundSupervisor)
            worker.root = root
            worker.baseline = {"image_store": str(root / "store")}
            output = root / "outputs" / "minia-PX-R001"
            output.mkdir(parents=True)
            (output / "sentinel").write_text("original attempt")
            archive = output.parent / "attempts" / "minia-PX-R001.attempt-001"
            attempt = lambda: worker._prepare_retry(case, receipt, 1)
            with (root / ".global-worker.lock").open("a+") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                self.assertFalse(attempt())
            lease.acquire(root, "prior", "pilot", cid="f" * 64)
            with patch.object(store, "pin_env", return_value={}), \
                    patch.object(store, "verify_namespace"), \
                    patch.object(lease, "reconcile", return_value={
                        "blocked": [{"reason": "orphan_container_alive"}]}):
                self.assertFalse(attempt())
            self.assertTrue(output.is_dir())
            self.assertFalse(archive.exists())
            lease.release(root, "prior", cid="f" * 64, proof={"cid": "f" * 64})
            (root / "STOP").write_text("other owner")
            self.assertFalse(attempt())
            (root / "STOP").unlink()
            self.assertTrue(attempt())
            self.assertFalse(output.exists())
            self.assertEqual((archive / "sentinel").read_text(), "original attempt")
            self.assertEqual(sched.verify_receipt(root, case), receipt)

    def _execution_case(self, root):
        reads = root / "reads"
        reads.mkdir()
        r1, r2 = reads / "R1.fastq.gz", reads / "R2.fastq.gz"
        r1.write_bytes(b"r1")
        r2.write_bytes(b"r2")
        case = sched.CasePair("H001", "H001", "synthetic", r1, r2)
        arm = {"tool_id": "idba-ud", "cohort": "synthetic", "alias": "H001",
               "image_sha256": "b" * 64, "input_sha256": case.input_hashes()}
        return case, arm

    @staticmethod
    def _finished(*_args, **_kwargs):
        return {"status": "finished", "log_sha256": "e" * 64, "peak_rss": 1}

    def test_missing_final_max_records_bounded_candidate_probes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case, arm = self._execution_case(root)
            output = root / "output"
            output.mkdir()
            report = ex.run_guarded({}, {}, arm, case, output, self._finished)
            self.assertEqual(report["failure_reason"], "no_final_max")
            diagnostic = report["final_max_diagnostic"]
            self.assertEqual(diagnostic["output_dir"], str(output))
            self.assertEqual([item["path"] for item in diagnostic["candidates"]],
                             [str(output / "conseq.csv"),
                              str(output / "scratch" / "conseq.csv")])
            for item in diagnostic["candidates"]:
                self.assertEqual((item["exists"], item["is_file"],
                                  item["is_symlink"]), (False, False, False))
                self.assertFalse([key for key in item if key.endswith("_error")])

    @unittest.skipIf(os.geteuid() == 0, "root bypasses directory permissions")
    def test_unreadable_final_max_candidate_is_not_reported_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case, arm = self._execution_case(root)
            output = root / "output"
            scratch = output / "scratch"
            scratch.mkdir(parents=True)
            (scratch / "conseq.csv").write_text(">final\nACGT\n")
            scratch.chmod(0)
            try:
                report = ex.run_guarded({}, {}, arm, case, output,
                                        self._finished)
            finally:
                scratch.chmod(0o755)
            self.assertEqual(report["failure_reason"], "no_final_max")
            first, second = report["final_max_diagnostic"]["candidates"]
            self.assertEqual(first["exists"], False)
            self.assertNotIn("exists_error", first)
            self.assertIsNone(second["exists"])
            self.assertEqual(second["exists_error"]["errno"], errno.EACCES)
            self.assertIn("Permission denied",
                          second["exists_error"]["message"])
            self.assertIsNone(second["is_file"])
            self.assertEqual(second["is_file_error"]["errno"], errno.EACCES)
            self.assertIsNone(second["is_symlink"])
            self.assertEqual(second["is_symlink_error"]["errno"], errno.EACCES)

    def test_terminal_receipt_is_not_resumed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case = arm("minia", "physical", "R001")
            sched.record_outcome(root, case, None, "failure",
                                 failure_reason="no_contigs")
            plan = {"pending": [case], "remap_arms": []}
            self.assertEqual(sched.resume(plan, root), [])

    def test_exploratory_admission_never_queries_available_space(self):
        def exploding_available(_path):
            raise AssertionError("Intent 018 forbids available-space queries")
        with tempfile.TemporaryDirectory() as tmp:
            root, store, workspace = (Path(tmp) / name for name in ("root", "store", "ws"))
            for path in (root, store, workspace):
                path.mkdir()
            registry = {"policy": {
                "dedicated_image_store_root": str(store),
                "frozen_seven_manifest_sha256": "f" * 64,
                "min_workspace_free_bytes": 32 * 1024 ** 3,
            }}
            baseline = {
                "schema": "ivanka.exploratory.storage-baseline.v1",
                "root": str(root), "image_store": str(store), "workspace": str(workspace),
                "base_store_bytes": 0, "frozen_manifest_sha256": "f" * 64,
                "active_job": None,
            }
            with patch.object(exploratory_space, "available", exploding_available):
                admitted = exploratory_space.admit(
                    registry, baseline, root, store, workspace, 1024)
                record = exploratory_space.initial(root, store, workspace, registry)
            self.assertIsNone(admitted["free_bytes"])
            self.assertEqual(admitted["admitted_reservation_bytes"], 1024)
            self.assertEqual(record["schema"], "ivanka.exploratory.storage-baseline.v1")
            with self.assertRaisesRegex(ValueError, "invalid or concurrently active"):
                exploratory_space.admit(
                    registry, dict(baseline, frozen_manifest_sha256="0" * 64),
                    root, store, workspace, 1024)

    def test_no_free_space_gate_or_real_sleep(self):
        from unittest.mock import patch
        def exploding_available(_path):
            raise OSError("statvfs unavailable")
        with patch.object(sched, "admit_arm", return_value={
                "free_bytes": None, "admitted_reservation_bytes": 1024}):
            decision = admission.evaluate({}, {}, Path("/tmp"), 1024,
                                          available=exploding_available)
        self.assertEqual(decision["action"], "retry")
        self.assertEqual(decision["reason"], "disk_space_gate_removed")
        self.assertIsNone(decision["free_bytes"])
        stamp, token, run_id = px_remap_dispatch._run_identity("R002", 1796025000)
        self.assertIsNotNone(remap_runner.RUN_ID.fullmatch(run_id))
        self.assertIn("r002", token)

    def test_supervisor_cycle_result_is_utc_stamped(self):
        import logging
        from assembler_bench import px_execution as ex
        self.assertEqual(ex.stamped({"status": "error", "remaining": 3}, now=0),
                         {"status": "error", "remaining": 3,
                          "at_utc": "1970-01-01T00:00:00Z"})
        self.assertEqual(ex.stamped("plain"), "plain")
        record = logging.LogRecord("px", logging.INFO, "", 0, "message", (), None)
        record.created = 0
        rendered = ex.UtcFormatter("%(asctime)sZ %(message)s",
                                   "%Y-%m-%dT%H:%M:%S").format(record)
        self.assertEqual(rendered, "1970-01-01T00:00:00Z message")


if __name__ == "__main__":
    unittest.main()
