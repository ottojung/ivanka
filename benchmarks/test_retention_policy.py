import os
from pathlib import Path
import tempfile
import unittest

from benchmarks import retained_artifacts as r
from benchmarks.retention_policy import allowed, TABLES
from benchmarks.podman_full_micall import OUTPUT_NAMES


class RetentionPolicyTests(unittest.TestCase):
    def test_metric_dependencies_and_no_extension_wildcards(self):
        self.assertTrue(set(OUTPUT_NAMES) <= TABLES)
        for name in ("conseq.csv", "conseq_all.csv", "nuc.csv", "remap_counts.csv",
                     "nuc.csv.zst", "nuc.csv.zst.meta.json", "scratch_nuc.csv",
                     "exact_coverage.json", "assembly_ivanka/contigs.fasta",
                     "assembly_ivanka/seeds.fasta", "logs/launcher.stderr.log"):
            self.assertTrue(allowed(name), name)
        for name in ("random.csv", "random.json", "random.log", "extra.fasta",
                     "prelim.csv", "scratch/random.csv", "scratch.tar.gz",
                     "foo/nuc.csv", "assembly_ivanka/nested/contigs.fasta",
                     "assembly_ivanka/arbitrary.log", "unknown.csv.zst.meta.json",
                     "../conseq.csv", "/nuc.csv", "coverage_maps/plot.png"):
            self.assertFalse(allowed(name), name)

    def test_full_tree_filter_rejects_unknown_artifacts_and_keeps_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm=Path(tmp).resolve()/"arm"
            scratch=arm/"scratch"
            scratch.mkdir(parents=True)
            native=scratch/"assembly_test"
            native.mkdir()
            (native/"contigs.fasta").write_text("ACGT")
            (native/"new-graph.gfa").write_text("temporary")
            (scratch/"nuc.csv").write_text("nuc")
            (scratch/"future.csv").write_text("temporary")
            (arm/"unknown.json").write_text("{}")
            (arm/"future.log").write_text("temporary")
            (arm/"prelim.csv").write_text("temporary")
            (arm/"podman.log").write_text("log")
            (arm/"stdout.log").write_text("legacy log")
            (arm/"extra").mkdir()
            (arm/"extra/nuc.csv").write_text("not a final")
            outside=arm.parent/"outside"
            outside.write_text("untouched")
            (arm/"symlink").symlink_to(outside)
            source={"image_id":"a"*64}
            seal,_=r.seal_terminal_evidence(arm,{"metrics":{"outputs":{
                "nuc.csv":{"sha256":r._hash(scratch/"nuc.csv")}}},
                "native_outputs":r.native_artifacts(arm)},source)
            with self.assertRaises(r.RetentionGateError):
                r.terminal_retire(arm,evidence_path=seal,source_hashes=source,container_dead=False)
            self.assertTrue((arm/"unknown.json").exists())
            result=r.terminal_retire(arm,evidence_path=seal,source_hashes=source,
                                     container_dead=True,compress_tables=False)
            self.assertTrue(result["policy_verified"])
            self.assertEqual({str(p.relative_to(arm)) for p in arm.rglob("*") if p.is_file()},
                {"nuc.csv","podman.log","stdout.log","assembly_test/contigs.fasta",
                 "terminal_evidence.json","terminal_evidence.json.sha256"})
            self.assertEqual(outside.read_text(),"untouched")
            replay=r.terminal_retire(arm,evidence_path=seal,source_hashes=source,
                                    container_dead=True,compress_tables=False)
            self.assertEqual(replay["removed_unlisted_files"],0)

    def test_unknown_sealed_output_refuses_before_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm=Path(tmp).resolve()
            scratch=arm/"scratch"
            scratch.mkdir()
            unknown=scratch/"unknown.csv"
            unknown.write_text("receipt dependency")
            source={"image_id":"a"*64}
            seal,_=r.seal_terminal_evidence(arm,{"metrics":{"outputs":{
                "unknown.csv":{"sha256":r._hash(unknown)}}}},source)
            with self.assertRaisesRegex(r.RetentionGateError,"unlisted scored output"):
                r.terminal_retire(arm,evidence_path=seal,source_hashes=source,container_dead=True)
            self.assertTrue(unknown.exists())


    def test_sam_metric_survives_raw_scratch_deletion(self):
        from benchmarks.assembler_bench.sam_metrics import public_diagnostics
        with tempfile.TemporaryDirectory() as tmp:
            arm=Path(tmp).resolve()
            scratch=arm/"scratch"
            scratch.mkdir()
            sam=scratch/"temp.sam"
            sam.write_bytes(b"read1\t0\tref\t1\t60\t2S3M\t*\t0\t0\tAAAAA\tIIIII\n")
            original=public_diagnostics(arm)["mapping"]
            self.assertEqual(original["status"],"measured")
            source={"image_id":"a"*64}
            seal,_=r.seal_terminal_evidence(arm,{"failure":{"error":"fixture"}},source)
            r.terminal_retire(arm,evidence_path=seal,source_hashes=source,
                              container_dead=True,compress_tables=False)
            self.assertFalse(sam.exists())
            self.assertEqual(public_diagnostics(arm)["mapping"],original)


class CleanupCommandTests(unittest.TestCase):
    def test_unsealed_directory_is_not_authority(self):
        from benchmarks.clean_run import clean_one, SharedStore
        with tempfile.TemporaryDirectory() as tmp:
            arm=Path(tmp).resolve()/"arm"
            arm.mkdir()
            (arm/"nuc.csv").write_text("counts")
            store=SharedStore(arm.parent/"shared")
            self.assertEqual(clean_one(arm,store,False)["status"],"conformant_unverified")
            (arm/"arbitrary.log").write_text("unlisted")
            for apply in (False,True):
                with self.assertRaisesRegex(ValueError,"no independently bound terminal seal"):
                    clean_one(arm,store,apply)
                self.assertTrue((arm/"arbitrary.log").exists())

    def test_cli_plan_and_apply_share_terminal_filter(self):
        from unittest.mock import patch
        from benchmarks.clean_run import clean_sealed
        from contextlib import nullcontext
        with tempfile.TemporaryDirectory() as tmp:
            arm=Path(tmp).resolve()/"arm"
            arm.mkdir()
            (arm/"unknown.csv").write_text("discard")
            (arm/"nuc.csv").write_text("counts")
            source={"image_id":"a"*64}
            evidence={"metrics":{"outputs":{"nuc.csv":{"sha256":r._hash(arm/"nuc.csv")}}}}
            seal,_=r.seal_terminal_evidence(arm,evidence,source)
            bound=r._load_sealed_evidence(seal,source)
            class Store:
                root=arm.parent
                def dead(self,cid):
                    return True
                def lease_active(self,cid):
                    return False
            with patch("benchmarks.clean_run.sealed_binding",return_value=(bound,source,"b"*64,None)), patch("benchmarks.clean_run.resource_pool.locked",return_value=nullcontext()), patch("benchmarks.clean_run._active_fds",return_value=None):
                plan=clean_sealed(arm,Store(),False)
                self.assertEqual(plan["status"],"planned")
                self.assertTrue((arm/"unknown.csv").exists())
                result=clean_sealed(arm,Store(),True)
                self.assertTrue(result["policy_verified"])
                self.assertFalse((arm/"unknown.csv").exists())
                self.assertEqual((arm/"nuc.csv").read_text(),"counts")


class InputAndLedgerBoundaries(unittest.TestCase):
    def test_mis_scoped_filter_cannot_delete_inputs_or_ledgers(self):
        from benchmarks.clean_run import discover
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            dataset = root / "synthetic"
            (dataset / "reads").mkdir(parents=True)
            (dataset / "hidden-truth").mkdir()
            mate = dataset / "reads/R1.fastq.gz"
            mate.write_bytes(b"immutable input")
            (dataset / "manifest.json").write_text(json.dumps({
                "schema": "ivanka.expanded.synthetic.hxb2.v2",
                "read_files": ["reads/R1.fastq.gz"], "hidden_truth_file": "hidden-truth/haplotypes.fasta"}))
            # False terminal markers in a dataset never make it an arm.
            (dataset / "case.json").write_text("{}")
            (dataset / "podman.log").write_text("not an execution proof")
            ledger = root / "campaign"
            ledger.mkdir()
            (ledger / "results.jsonl").write_text("{}")
            attempts = root / "receipts/attempts"
            attempts.mkdir(parents=True)
            prior = attempts / "attempt-001.json"
            prior.write_text("previous failure evidence")
            for candidate in (root, dataset, dataset/"reads", ledger, attempts):
                with self.subTest(candidate=candidate.name), self.assertRaises(r.RetentionGateError):
                    r.prune_unlisted(candidate, container_dead=lambda: True)
            self.assertEqual(mate.read_bytes(), b"immutable input")
            self.assertEqual(prior.read_text(), "previous failure evidence")
            self.assertTrue((ledger / "results.jsonl").exists())
            self.assertNotIn(dataset, list(discover(root, root/"shared")))

    def test_calibration_plan_boundary_even_when_all_reads_are_missing(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "plan.json").write_text(json.dumps({"schema":"ivanka.synthetic.calibration.v2"}))
            (root / "misc").write_text("not a run")
            with self.assertRaisesRegex(r.RetentionGateError, "input or campaign boundary"):
                r.prune_unlisted(root, container_dead=lambda: True)
            self.assertTrue((root/"misc").exists())

    def test_genuine_arm_scratch_reads_can_still_be_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = Path(tmp).resolve()
            reads = arm/"scratch/reads"
            reads.mkdir(parents=True)
            (reads/"R1.fastq.gz").write_bytes(b"disposable copy")
            source={"image_id":"a"*64}
            seal,_=r.seal_terminal_evidence(arm,{"failure":{"error":"test"}},source)
            result=r.terminal_retire(arm,evidence_path=seal,source_hashes=source,
                                     container_dead=True,compress_tables=False)
            self.assertTrue(result["policy_verified"])
            self.assertFalse(reads.exists())


class VisualRetirementTests(unittest.TestCase):
    """Nested plot/PDF cleanup never outranks sealed evidence or escapes the arm."""

    def test_pdf_is_never_allowlisted_at_any_scope(self):
        for name in ("figure.pdf", "coverage_maps/plot.pdf",
                     "assembly_ivanka/figure.pdf", "logs/plot.pdf",
                     "figure.svg", "scratch_figure.pdf"):
            self.assertFalse(allowed(name), name)

    def test_nested_visuals_removed_with_hardlink_aware_accounting(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = Path(tmp).resolve() / "arm"
            nested = arm / "diagnostics" / "deep" / "plots"
            nested.mkdir(parents=True)
            pdf = nested / "figure.pdf"
            pdf.write_bytes(b"%PDF-1.4\n" * 100)
            png = arm / "diagram.png"
            png.write_bytes(b"\x89PNG\r\n" * 100)
            kept = arm / "nuc.csv"
            kept.write_text("counts\n")
            outside = arm.parent / "shared.pdf"
            outside.write_bytes(b"shared\n" * 100)
            os.link(outside, arm / "hardlinked.pdf")
            expected_allocated = sum(
                p.stat().st_blocks * 512 for p in (pdf, png))
            report = r.remove_visuals(arm)
            self.assertEqual(report["removed_images"], 3)
            self.assertEqual(report["removed_image_allocated_bytes"],
                             expected_allocated)
            self.assertEqual(report["removed_image_directories"], 3)
            self.assertFalse(nested.exists())
            self.assertFalse((arm / "diagnostics").exists())
            self.assertTrue(kept.exists())
            self.assertEqual(outside.read_bytes(), b"shared\n" * 100)
            replay = r.remove_visuals(arm)
            self.assertEqual(replay["removed_images"], 0)
            self.assertEqual(replay["removed_image_allocated_bytes"], 0)
            self.assertEqual(replay["removed_image_directories"], 0)

    def test_symlinked_visuals_are_unlinked_but_never_followed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            arm = base / "arm"
            arm.mkdir()
            outside = base / "outside"
            outside.mkdir()
            target = outside / "target.pdf"
            target.write_bytes(b"outside evidence\n")
            nested = outside / "nested.pdf"
            nested.write_bytes(b"nested evidence\n")
            (arm / "linked-dir").symlink_to(outside, target_is_directory=True)
            (arm / "linked.pdf").symlink_to(target)
            report = r.remove_visuals(arm)
            self.assertEqual(report["removed_image_symlinks"], 1)
            self.assertEqual(report["removed_images"], 0)
            self.assertFalse(os.path.lexists(arm / "linked.pdf"))
            self.assertTrue(target.exists())
            self.assertTrue(nested.exists())
            self.assertTrue((arm / "linked-dir").is_symlink())

    def test_visual_named_directory_symlink_is_unlinked_without_following(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            arm = base / "arm"
            nested = arm / "diagnostics" / "deep"
            nested.mkdir(parents=True)
            outside = base / "outside"
            outside.mkdir()
            (outside / "evidence.pdf").write_bytes(b"outside evidence\n")
            pages = nested / "pages.pdf"
            pages.symlink_to(outside, target_is_directory=True)
            plain_dir_link = arm / "linked-dir"
            plain_dir_link.symlink_to(outside, target_is_directory=True)
            report = r.remove_visuals(arm)
            self.assertEqual(report["removed_image_symlinks"], 1)
            self.assertFalse(os.path.lexists(pages))
            # A non-visual directory symlink is still not traversed or removed.
            self.assertTrue(plain_dir_link.is_symlink())
            # The emptied nested chain is pruned, but the arm itself survives.
            self.assertFalse((arm / "diagnostics").exists())
            self.assertTrue(arm.is_dir())
            self.assertEqual((outside / "evidence.pdf").read_bytes(),
                             b"outside evidence\n")
            replay = r.remove_visuals(arm)
            self.assertEqual(replay["removed_image_symlinks"], 0)
            self.assertEqual(replay["removed_image_directories"], 0)

    def test_scratch_reclaim_unlinks_visual_directory_symlink(self):
        from benchmarks.assembler_bench import px_retention as px
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            arm = base / "arm"
            scratch = arm / "scratch"
            scratch.mkdir(parents=True)
            (scratch / "reads.fastq").write_text("@r\nA\n+\n#\n")
            outside = base / "outside"
            outside.mkdir()
            (outside / "evidence.pdf").write_bytes(b"outside evidence\n")
            link = arm / "plots.pdf"
            link.symlink_to(outside, target_is_directory=True)
            px._remove(scratch)
            self.assertFalse(scratch.exists())
            self.assertFalse(os.path.lexists(link))
            self.assertEqual((outside / "evidence.pdf").read_bytes(),
                             b"outside evidence\n")

    def test_terminal_retire_preserves_visuals_until_sealed_binding_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = Path(tmp).resolve() / "arm"
            arm.mkdir()
            final = arm / "nuc.csv"
            final.write_text("counts\n")
            nested = arm / "plots" / "deep"
            nested.mkdir(parents=True)
            pdf = nested / "figure.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            source = {"image_id": "a" * 64}
            seal, _ = r.seal_terminal_evidence(arm, {"metrics": {"outputs": {
                "nuc.csv": {"sha256": r._hash(final)}}}}, source)
            with self.assertRaisesRegex(r.RetentionGateError,
                                        "container has not terminated"):
                r.terminal_retire(arm, evidence_path=seal,
                                  source_hashes=source, container_dead=False)
            self.assertTrue(pdf.exists())
            final.write_text("changed\n")
            with self.assertRaisesRegex(r.RetentionGateError,
                                        "retained output changed"):
                r.terminal_retire(arm, evidence_path=seal,
                                  source_hashes=source, container_dead=True,
                                  compress_tables=False)
            self.assertTrue(pdf.exists())
            with self.assertRaisesRegex(r.RetentionGateError,
                                        "source hashes differ"):
                r.terminal_retire(arm, evidence_path=seal,
                                  source_hashes={"image_id": "b" * 64},
                                  container_dead=True, compress_tables=False)
            self.assertTrue(pdf.exists())
            final.write_text("counts\n")
            result = r.terminal_retire(arm, evidence_path=seal,
                                       source_hashes=source, container_dead=True,
                                       compress_tables=False)
            self.assertTrue(result["policy_verified"])
            self.assertFalse(pdf.exists())
            self.assertFalse((arm / "plots").exists())

    def test_failure_receipt_keeps_logs_and_removes_nested_visuals(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = Path(tmp).resolve() / "arm"
            scratch = arm / "scratch"
            scratch.mkdir(parents=True)
            (scratch / "junk.tmp").write_text("temporary\n")
            logs = arm / "logs"
            logs.mkdir()
            log = logs / "launcher.stderr.log"
            log.write_text("failure detail\n")
            podman = arm / "podman.log"
            podman.write_text("container log\n")
            nested = arm / "coverage_maps" / "pages"
            nested.mkdir(parents=True)
            pdf = nested / "report.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            svg = arm / "coverage_maps" / "coverage.svg"
            svg.write_text("<svg/>")
            source = {"receipt": "c" * 64}
            seal, _ = r.seal_terminal_evidence(
                arm, {"failure": {"error": "watchdog"}}, source)
            report = r.terminal_retire(arm, evidence_path=seal,
                                       source_hashes=source,
                                       container_dead=True,
                                       compress_tables=False)
            self.assertTrue(report["policy_verified"])
            self.assertFalse(pdf.exists())
            self.assertFalse(svg.exists())
            self.assertFalse((arm / "coverage_maps").exists())
            self.assertFalse(scratch.exists())
            self.assertEqual(log.read_text(), "failure detail\n")
            self.assertEqual(podman.read_text(), "container log\n")
            self.assertTrue(seal.exists())

    def test_relative_arm_path_still_prunes_nested_visual_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            nested = base / "arm" / "plots" / "deep"
            nested.mkdir(parents=True)
            (nested / "figure.pdf").write_bytes(b"%PDF-1.4\n")
            previous = os.getcwd()
            try:
                os.chdir(base)
                report = r.remove_visuals(Path("arm"))
            finally:
                os.chdir(previous)
            self.assertEqual(report["removed_image_directories"], 2)
            self.assertTrue((base / "arm").is_dir())
            self.assertFalse((base / "arm" / "plots").exists())


class VisualRetirementBoundaryTests(unittest.TestCase):
    """Refusal and replay boundaries of nested visual cleanup."""

    def test_mixed_case_visuals_are_retired_without_pruning_nonempty_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = Path(tmp).resolve() / "arm"
            deep = arm / "diagnostics" / "deep"
            deep.mkdir(parents=True)
            (deep / "REPORT.PDF").write_bytes(b"%PDF-1.4\n")
            (deep / "plot.SVG").write_text("<svg/>")
            kept = arm / "diagnostics" / "kept.json"
            kept.write_text("{}\n")
            report = r.remove_visuals(arm)
            self.assertEqual(report["removed_images"], 2)
            self.assertFalse(deep.exists())
            self.assertTrue((arm / "diagnostics").is_dir())
            self.assertEqual(kept.read_text(), "{}\n")

    def test_remove_visuals_refuses_a_symlinked_or_non_directory_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            target = base / "target"
            target.mkdir()
            (target / "plot.png").write_bytes(b"\x89PNG")
            linked = base / "linked"
            linked.symlink_to(target, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "unsafe benchmark output"):
                r.remove_visuals(linked)
            self.assertTrue((target / "plot.png").exists())
            regular = base / "regular"
            regular.write_text("not a directory")
            with self.assertRaisesRegex(ValueError, "unsafe benchmark output"):
                r.remove_visuals(regular)

    def test_tampered_seal_sidecar_refuses_before_visual_removal(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = Path(tmp).resolve() / "arm"
            arm.mkdir()
            final = arm / "nuc.csv"
            final.write_text("counts\n")
            nested = arm / "plots"
            nested.mkdir()
            pdf = nested / "figure.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            source = {"image_id": "a" * 64}
            seal, sidecar = r.seal_terminal_evidence(
                arm, {"metrics": {"outputs": {
                    "nuc.csv": {"sha256": r._hash(final)}}}}, source)
            sidecar.write_text("0" * 64 + "\n")
            with self.assertRaisesRegex(r.RetentionGateError,
                                        "terminal evidence hash mismatch"):
                r.terminal_retire(arm, evidence_path=seal,
                                  source_hashes=source, container_dead=True,
                                  compress_tables=False)
            self.assertTrue(pdf.exists())
            self.assertEqual(final.read_text(), "counts\n")

    def test_symlinked_scratch_root_is_refused_before_promotion_or_deletion(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            arm = base / "arm"
            arm.mkdir()
            real = base / "real_scratch"
            real.mkdir()
            reads = real / "reads.fastq"
            reads.write_text("@r\nA\n+\n#\n")
            (arm / "scratch").symlink_to(real, target_is_directory=True)
            final = arm / "nuc.csv"
            final.write_text("counts\n")
            source = {"image_id": "a" * 64}
            seal, _ = r.seal_terminal_evidence(
                arm, {"metrics": {"outputs": {
                    "nuc.csv": {"sha256": r._hash(final)}}}}, source)
            with self.assertRaisesRegex(ValueError, "unsafe benchmark scratch"):
                r.terminal_retire(arm, evidence_path=seal,
                                  source_hashes=source, container_dead=True,
                                  compress_tables=False)
            self.assertTrue(reads.exists())
            self.assertTrue((arm / "scratch").is_symlink())
            self.assertEqual(final.read_text(), "counts\n")

    def test_terminal_retire_replay_after_visual_pruning_removes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            arm = Path(tmp).resolve() / "arm"
            arm.mkdir()
            final = arm / "nuc.csv"
            final.write_text("counts\n")
            nested = arm / "plots" / "deep"
            nested.mkdir(parents=True)
            (nested / "figure.pdf").write_bytes(b"%PDF-1.4\n")
            source = {"image_id": "a" * 64}
            seal, _ = r.seal_terminal_evidence(
                arm, {"metrics": {"outputs": {
                    "nuc.csv": {"sha256": r._hash(final)}}}}, source)
            first = r.terminal_retire(arm, evidence_path=seal,
                                      source_hashes=source,
                                      container_dead=True,
                                      compress_tables=False)
            self.assertEqual(first["removed_images"], 1)
            self.assertFalse((arm / "plots").exists())
            replay = r.terminal_retire(arm, evidence_path=seal,
                                       source_hashes=source,
                                       container_dead=True,
                                       compress_tables=False)
            self.assertFalse(replay["retired"])
            self.assertEqual(replay["removed_images"], 0)
            self.assertEqual(replay["removed_unlisted_files"], 0)
            self.assertEqual(final.read_text(), "counts\n")
