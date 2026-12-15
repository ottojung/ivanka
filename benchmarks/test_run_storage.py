"""Lossless and fail-closed checkout snapshot representations."""
import gzip
from pathlib import Path
import tempfile
import unittest

from assembler_bench import run_storage, public_vocabulary


class RunStorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.site = Path(self.tmp.name) / "site"
        (self.site / "data").mkdir(parents=True)
        self.plain = self.site / "data/runs.json"
        self.compressed = self.plain.with_suffix(".json.gz")
        self.raw = b'{"runs": [], "x": true}\n'
        self.plain.write_bytes(self.raw)

    def test_durable_atomic_write_syncs_file_then_parent(self):
        import os
        import stat
        from unittest.mock import patch
        events=[]
        real_sync=os.fsync
        def record(fd):
            events.append(stat.S_ISDIR(os.fstat(fd).st_mode))
            real_sync(fd)
        with patch.object(run_storage.os,"fsync",side_effect=record):
            run_storage.atomic_write(self.plain,b"new",sync_parent=True)
        self.assertEqual(events,[False,True])
        self.assertEqual(self.plain.read_bytes(),b"new")

    def test_durable_atomic_write_reports_uncertain_directory_commit(self):
        import os
        import stat
        from unittest.mock import patch
        real_sync=os.fsync
        def fail_directory(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("directory sync fixture")
            real_sync(fd)
        with patch.object(run_storage.os,"fsync",side_effect=fail_directory):
            with self.assertRaisesRegex(OSError,"directory sync"):
                run_storage.atomic_write(self.plain,b"new",sync_parent=True)
        self.assertEqual(self.plain.read_bytes(),b"new")
        self.assertEqual(list(self.plain.parent.glob("*.pending")),[])

    def test_exact_roundtrip_and_idempotence(self):
        self.assertTrue(run_storage.migrate(self.site))
        self.assertFalse(self.plain.exists())
        self.assertEqual(run_storage.read_bytes(self.site), self.raw)
        frame = self.compressed.read_bytes()
        self.assertEqual(frame, run_storage.encode(self.raw, self.compressed))
        self.assertFalse(run_storage.write_bytes(self.site, self.raw))
        self.assertFalse(run_storage.migrate(self.site))
        self.assertTrue(run_storage.materialize(self.site))
        self.assertEqual(self.plain.read_bytes(), self.raw)
        self.assertFalse(self.compressed.exists())
        self.assertFalse(run_storage.materialize(self.site))

    def test_writes_keep_representation_and_types(self):
        run_storage.migrate(self.site)
        other = Path(self.tmp.name) / "other"
        (other / "data").mkdir(parents=True)
        run_storage.write_bytes(other, b'{"x":true,"runs":[]}')
        self.assertFalse(run_storage.replace_json(other, self.site))
        run_storage.write_bytes(other, b'{"x":1,"runs":[]}')
        self.assertTrue(run_storage.replace_json(other, self.site))
        self.assertEqual(run_storage.read_bytes(self.site), b'{"x":1,"runs":[]}')
        self.assertFalse(self.plain.exists())

    def test_ambiguous_and_corrupt_fail_closed(self):
        self.compressed.write_bytes(gzip.compress(self.raw))
        with self.assertRaises(ValueError):
            run_storage.read(self.site)
        self.plain.unlink()
        self.compressed.write_bytes(b"not gzip")
        with self.assertRaises(gzip.BadGzipFile):
            run_storage.read(self.site)

    def test_symlink_refused(self):
        self.compressed.symlink_to(self.plain)
        with self.assertRaises(ValueError):
            run_storage.read(self.site)

    def test_write_json_matches_canonical_bytes_in_both_representations(self):
        import json
        document = {"runs": [{"alias": "R-001", "score": {"x": 1.5, "y": None}}],
                    "unicode": "Čα", "values": [0, -1, 2.5e-3, True, False, None]}
        expected = (json.dumps(document, sort_keys=True,
                               separators=(",", ":")) + "\n").encode()
        self.assertTrue(run_storage.write_json(self.site, document))
        self.assertEqual(self.plain.read_bytes(), expected)
        self.assertFalse(run_storage.write_json(self.site, document))
        run_storage.migrate(self.site)
        self.assertFalse(run_storage.write_json(self.site, document))
        changed = {**document, "extra": 1}
        self.assertTrue(run_storage.write_json(self.site, changed))
        expected = (json.dumps(changed, sort_keys=True,
                               separators=(",", ":")) + "\n").encode()
        self.assertEqual(run_storage.read_bytes(self.site), expected)
        self.assertEqual(self.compressed.read_bytes(),
                         run_storage.encode(expected, self.compressed))

    def test_write_json_streams_without_materializing_payload(self):
        from unittest.mock import patch
        document = {"runs": [{"value": "y" * 1000}]}
        self.assertTrue(run_storage.write_json(self.site, document))
        for representation in (self.plain, self.compressed):
            with self.subTest(representation=representation.name):
                if representation is self.compressed:
                    run_storage.migrate(self.site)
                with patch.object(run_storage.json, "dumps",
                                  side_effect=AssertionError("materialized")), \
                     patch.object(run_storage, "read_bytes",
                                  side_effect=AssertionError("materialized")), \
                     patch.object(run_storage, "encode",
                                  side_effect=AssertionError("materialized")):
                    self.assertFalse(run_storage.write_json(self.site, document))

    def test_write_json_file_streams_canonical_document(self):
        import json
        from unittest.mock import patch
        document = {"runs": [{"alias": "R-001", "score": {"x": 1.5}}],
                    "unicode": "Čα", "values": [0, -1, 2.5e-3, True, False, None]}
        compact = Path(self.tmp.name) / "asset.json"
        indented = Path(self.tmp.name) / "mapping.json"
        with patch.object(run_storage.json, "dumps",
                          side_effect=AssertionError("materialized")):
            run_storage.write_json_file(compact, document)
            run_storage.write_json_file(indented, document, indent=2)
        self.assertEqual(compact.read_text(),
                         json.dumps(document, sort_keys=True,
                                    separators=(",", ":")) + "\n")
        self.assertEqual(indented.read_text(),
                         json.dumps(document, sort_keys=True, indent=2) + "\n")
        self.assertEqual(list(Path(self.tmp.name).glob("*.pending")), [])

    def test_write_json_file_refuses_symlink_destination(self):
        target = Path(self.tmp.name) / "asset.json"
        target.symlink_to(Path(self.tmp.name) / "elsewhere.json")
        with self.assertRaises(ValueError):
            run_storage.write_json_file(target, {"runs": []})
        self.assertFalse((Path(self.tmp.name) / "elsewhere.json").exists())

    def test_canonical_sha256_matches_canonical_bytes_without_materializing(self):
        import hashlib
        import json
        from unittest.mock import patch
        document = {"runs": [{"alias": "R-001", "score": {"x": 1.5, "y": None}}],
                    "unicode": "Čα", "values": [0, -1, 2.5e-3, True, False, None]}
        canonical = json.dumps(document, sort_keys=True, separators=(",", ":"))
        expected = hashlib.sha256(canonical.encode()).hexdigest()
        with patch.object(run_storage.json, "dumps",
                          side_effect=AssertionError("materialized")):
            self.assertEqual(run_storage.canonical_sha256(document), expected)
            self.assertNotEqual(run_storage.canonical_sha256({**document, "x": 1}),
                                expected)

    def test_install_reuses_encoded_snapshot_without_serializing(self):
        from unittest.mock import patch
        source = Path(self.tmp.name) / "staged" / "data"
        source.mkdir(parents=True)
        staged = source / "runs.json"
        staged.write_bytes(self.raw)
        with patch.object(run_storage.json, "dumps",
                          side_effect=AssertionError("serialized")), \
             patch.object(run_storage.json, "dump",
                          side_effect=AssertionError("serialized")):
            self.assertTrue(run_storage.install(self.site, staged))
        self.assertEqual(self.plain.read_bytes(), self.raw)
        self.assertEqual(list((self.site / "data").glob("*.pending")), [])

    def test_install_requires_the_checkout_representation(self):
        run_storage.migrate(self.site)
        source = Path(self.tmp.name) / "staged" / "data"
        source.mkdir(parents=True)
        plain = source / "runs.json"
        plain.write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError, "representation differs"):
            run_storage.install(self.site, plain)
        compressed = source / "runs.json.gz"
        compressed.write_bytes(run_storage.encode(self.raw, compressed))
        self.assertTrue(run_storage.install(self.site, compressed))
        self.assertEqual(run_storage.read_bytes(self.site), self.raw)

    def test_install_refuses_symlink_destination(self):
        source = Path(self.tmp.name) / "staged" / "data"
        source.mkdir(parents=True)
        staged = source / "runs.json"
        staged.write_bytes(self.raw)
        self.plain.unlink()
        self.plain.symlink_to(staged)
        with self.assertRaises(ValueError):
            run_storage.install(self.site, staged)

    def test_write_json_creates_plain_when_absent(self):
        import json
        empty = Path(self.tmp.name) / "empty"
        (empty / "data").mkdir(parents=True)
        document = {"runs": [], "value": 1}
        self.assertTrue(run_storage.write_json(empty, document))
        self.assertEqual(
            (empty / "data/runs.json").read_text(),
            json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n")
        self.assertFalse(run_storage.write_json(empty, document))

    def test_current_runs_write_delegates_snapshot_to_streaming_writer(self):
        from unittest.mock import patch
        from assembler_bench import current_runs
        public = {"runs": [{"id": "current-real-micall-2026-12-11",
                            "cohort": "real", "sample_count": 0,
                            "tools": ["ivanka"], "tool_progress": {},
                            "expected_sample_count": 1,
                            "samples": []}]}
        with patch.object(current_runs, "blank_mapping",
                          return_value={"schema": "test"}), \
             patch("assembler_bench.run_storage.write_json",
                   return_value=False) as writer:
            self.assertFalse(current_runs.write(self.site, public, {"schema": "test"}))
        writer.assert_called_once_with(self.site, public)

    def test_large_ascii_vocabulary_prefilter_preserves_regex_results(self):
        from unittest.mock import patch
        # Force literal starts across every window boundary, including the
        # unbounded whitespace of the two-word token. Non-ASCII uses the
        # original Unicode regex semantics.
        examples = ("QUALIFICATION", "INELIGIBLE", "gAtEs", "aggregate",
                    "gateside", "xgate", "PX" + " \t" * 30 + "CANDIDATE",
                    "px_candidate", "qualİf", "px\u2003candidate", "αgateβ",
                    "qualif ineligib gates PX CANDIDATE", "clean")
        with patch.object(public_vocabulary, "SCAN_CHUNK", 16):
            for padding in range(16):
                for example in examples:
                    text = "x" * padding + " " + example + " " + "x" * 40
                    expected = [token.pattern for token in public_vocabulary.TOKENS
                                if token.search(text)]
                    with self.subTest(padding=padding, example=example):
                        self.assertEqual(public_vocabulary.find_tokens(text), expected)

    def test_object_vocabulary_scan_matches_serialized_json(self):
        import json
        import random
        from unittest.mock import patch
        rng = random.Random(861)
        strings = ("clean", "gate", "aggregate", "gateside", "qualification", "ineligible",
                   "px candidate", "px\tcandidate", "px" + " " * 50 + "candidate",
                   "qualİf", "αgateβ", "\\ngate", "\npx candidate", "candidate", "px")

        def tree(depth):
            if depth and rng.randrange(3):
                if rng.randrange(2):
                    return {rng.choice(strings): tree(depth - 1) for _ in range(4)}
                return [tree(depth - 1) for _ in range(5)]
            return rng.choice((*strings, None, 1, True, 0.5))

        with patch.object(public_vocabulary, "SCAN_CHUNK", 32):
            for obj in [tree(5) for _ in range(100)] + [
                    {"runs": [{"samples": [{"name": "px"}, {"name": "candidate"}]}]},
                    ("aggregate", "gate"), {1: "px candidate", 2: "clean"}]:
                self.assertEqual(public_vocabulary.find_object_tokens(obj),
                                 public_vocabulary.find_tokens(json.dumps(obj, sort_keys=True)))
        with self.assertRaises(TypeError):
            public_vocabulary.find_object_tokens({"gate": 1, 2: "clean"})
        with self.assertRaises(TypeError):
            public_vocabulary.find_object_tokens({"gate": 1, "later": object()})

    def test_private_identifier_scan_matches_whole_report_json(self):
        import json
        import random
        from assembler_bench import public_validation, site_build
        from assembler_bench.public_vocabulary import contains_private_identifier
        from unittest.mock import patch
        strings = ("/workspace/", "/HOME/", "_R1_001", ".FASTQ.GZ",
                   "private-sample", "patient_name", "PATIENT-ID", "patient",
                   "_id", "private", "-sample", "/work", "space/", "clean",
                   "fastq", "patİent-id", "a\\/home/b", "α/private_sample")
        rng = random.Random(117)

        def tree(depth):
            if depth and rng.randrange(3):
                if rng.randrange(2):
                    return {rng.choice(strings): tree(depth - 1) for _ in range(3)}
                return [tree(depth - 1) for _ in range(4)]
            return rng.choice((*strings, None, True, 1, 0.5))

        docs = [tree(6) for _ in range(150)] + [
            {"runs": [{"samples": [{"name": "patient"}, {"name": "_id"}]}]},
            {"runs": [{"samples": [{"/workspace/": "clean"}]}]},
            {"runs": [{"samples": [{"note": "/home/private.fastq"}]}]},
            {"runs": [{"samples": [{"note": "clean"}]}]},
            {1: "clean", "2": "clean"},
        ]
        for doc in docs:
            expected = bool(public_validation.SECRET.search(json.dumps(doc)))
            self.assertEqual(bool(site_build.SECRET.search(json.dumps(doc))), expected)
            self.assertEqual(contains_private_identifier(doc), expected)
        report = {"runs": [{"samples": [{"note": "clean"} for _ in range(100)]}]}
        dumps = json.dumps

        def prohibit_full_report(value, *args, **kw):
            if value is report:
                raise AssertionError("full report serialization")
            return dumps(value, *args, **kw)

        with patch.object(json, "dumps", side_effect=prohibit_full_report):
            self.assertFalse(contains_private_identifier(report))
            report["runs"][0]["samples"][-1]["note"] = "patient-id"
            self.assertTrue(contains_private_identifier(report))

    def test_public_vocabulary_reads_compressed_text(self):
        from unittest.mock import patch
        with patch.object(public_vocabulary, "find_tokens", return_value=["marker"]) as scan:
            run_storage.migrate(self.site)
            hits = public_vocabulary.scan_tree(self.site)
        self.assertEqual(hits, {"data/runs.json.gz": ["marker"]})
        scan.assert_called_once_with(self.raw.decode())

    def test_remap_commit_keeps_compression_and_logical_proof(self):
        import hashlib
        import json
        from unittest.mock import patch
        from assembler_bench import remap_cohort_publication as remap
        run_storage.migrate(self.site)
        before = run_storage.read_bytes(self.site)
        merged = {"runs": [], "x": 2}
        with patch.object(remap.current_publish, "monotone") as monotone:
            proof = remap._commit_report(
                site=self.site, report_path=self.compressed, before=before,
                merged=merged, proof={}, validate=False)
        monotone.assert_called_once_with(json.loads(before), merged)
        self.assertEqual(run_storage.read(self.site), merged)
        self.assertFalse(self.plain.exists())
        self.assertEqual(proof["report_sha256"],
                         hashlib.sha256(run_storage.read_bytes(self.site)).hexdigest())
