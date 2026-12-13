"""Lossless single-fetch data branch, bounded restore, and source-only Pages."""
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from assembler_bench import branch_data, public_validation, run_storage, site_build

SITE = Path(__file__).resolve().parents[1] / "site" / "bench"


class BranchDataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.files = {name: (json.dumps({"asset":name,"values":list(range(60))})+"\n").encode()
                      for name in branch_data.ASSETS}

    def test_deterministic_exact_roundtrip(self):
        frame = branch_data.pack(self.files)
        self.assertEqual(frame, branch_data.pack(self.files))
        self.assertEqual(branch_data.unpack(frame), self.files)
        site = self.root/"site"
        site.mkdir()
        branch_data.restore(frame,site)
        for name, value in self.files.items():
            path = site/"data"/name
            actual = (gzip.decompress(path.with_suffix(".json.gz").read_bytes())
                      if name=="runs.json" else path.read_bytes())
            self.assertEqual(actual,value)

    def test_corrupted_and_invalid_inputs_refused(self):
        with self.assertRaises(ValueError):
            branch_data.pack({})
        frame = branch_data.pack(self.files)
        raw = bytearray(gzip.decompress(frame))
        raw[-2] ^= 1
        with self.assertRaisesRegex(ValueError,"digest mismatch"):
            branch_data.unpack(gzip.compress(raw))
        with self.assertRaisesRegex(ValueError,"trailing"):
            branch_data.unpack(gzip.compress(gzip.decompress(frame)+b"x"))
        with self.assertRaises(ValueError):
            branch_data.unpack(b"")
        with patch.object(branch_data,"MAX_DECODED",16):
            with self.assertRaisesRegex(ValueError,"decoded"):
                branch_data.unpack(frame)

    def test_streaming_decoded_budget_and_declared_lengths(self):
        raw = gzip.decompress(branch_data.pack(self.files))
        with patch.object(branch_data, "MAX_DECODED", len(raw)):
            self.assertEqual(branch_data.unpack(gzip.compress(raw)), self.files)
            with self.assertRaisesRegex(ValueError, "decoded snapshot size"):
                branch_data.unpack(gzip.compress(raw + b"x"))
        with patch.object(branch_data, "MAX_DECODED", len(raw)-1):
            with self.assertRaisesRegex(ValueError, "decoded snapshot size"):
                branch_data.unpack(gzip.compress(raw))
        with self.assertRaisesRegex(ValueError, "asset length"):
            branch_data.unpack(gzip.compress(raw[:-1]))
        with self.assertRaisesRegex(ValueError, "snapshot header"):
            branch_data.unpack(gzip.compress(b" " * 16385 + b"\n"))

    def test_streaming_pack_preserves_logical_bytes_and_limits(self):
        frame = branch_data.pack(self.files)
        raw = gzip.decompress(frame)
        with patch.object(branch_data, "MAX_DECODED", len(raw)):
            self.assertEqual(branch_data.pack(self.files), frame)
        with patch.object(branch_data, "MAX_DECODED", len(raw)-1):
            with self.assertRaisesRegex(ValueError, "decoded limit"):
                branch_data.pack(self.files)
        with patch.object(branch_data, "MAX_COMPRESSED", len(frame)-1):
            with self.assertRaisesRegex(ValueError, "raw file size budget"):
                branch_data.pack(self.files)
        # An older publisher may use gzip.compress rather than GzipFile.
        # Logical identity, not compressor-specific framing, defines a no-op.
        legacy = gzip.compress(raw, compresslevel=4, mtime=0)
        self.assertEqual(branch_data.unpack(legacy), self.files)
        self.assertEqual(branch_data.unpack(frame), self.files)

    def test_stage_restores_remote_without_git_data(self):
        src = self.root/"source"
        shutil.copytree(SITE,src,ignore=shutil.ignore_patterns("data"))
        dest,prior=self.root/"stage",self.root/"prior"
        branch=Mock()
        branch.tip.return_value="a"*40
        branch.read.return_value=branch_data.pack(self.files)
        with patch.object(site_build,"validate_public_site") as validate:
            branch_data.stage(branch,src,dest,prior)
            validate.assert_called_once()
        staged = validate.call_args.args[0]
        # Validation happens on the private transaction tree before the one
        # atomic install, so the public destination never carries a partial copy.
        self.assertEqual(staged.name, "site")
        self.assertEqual(staged.parent.parent, dest.parent)
        self.assertEqual(prior.read_text().strip(),"a"*40)
        self.assertFalse((src/"data").exists())
        self.assertEqual(gzip.decompress((dest/"data/runs.json.gz").read_bytes()),self.files["runs.json"])

    def test_stage_failure_leaves_no_partial_destination_or_prior(self):
        src = self.root/"stage-source"
        shutil.copytree(SITE, src, ignore=shutil.ignore_patterns("data"))
        branch = Mock()
        branch.tip.return_value = "a"*40
        branch.read.return_value = branch_data.pack(self.files)

        def attempt(dest, prior, patcher):
            with patcher:
                with self.assertRaises((OSError, ValueError)):
                    branch_data.stage(branch, src, dest, prior)
            self.assertFalse(dest.exists())
            self.assertFalse(prior.exists())
            leftovers = [path.name for path in self.root.iterdir()
                         if path.name.startswith(".ivanka-stage-")
                         or path.name.endswith(".pending")]
            self.assertEqual(leftovers, [])

        attempt(self.root/"stage-restore", self.root/"prior-restore",
                patch.object(branch_data, "restore",
                             side_effect=OSError("injected restore failure")))
        attempt(self.root/"stage-validate", self.root/"prior-validate",
                patch.object(site_build, "validate_public_site",
                             side_effect=ValueError("injected validation failure")))

        dest, prior = self.root/"stage-prior", self.root/"prior-marker"
        real_replace = branch_data.os.replace

        def fail_prior(source, target):
            if Path(target) == prior:
                raise OSError("injected prior install failure")
            return real_replace(source, target)

        with patch.object(site_build, "validate_public_site"):
            with patch.object(branch_data.os, "replace", side_effect=fail_prior):
                with self.assertRaisesRegex(OSError, "prior install"):
                    branch_data.stage(branch, src, dest, prior)
            self.assertFalse(dest.exists())
            self.assertFalse(prior.exists())
            # A clean retry still succeeds after each failed transaction.
            branch_data.stage(branch, src, dest, prior)
        self.assertEqual(prior.read_text().strip(), "a"*40)
        self.assertTrue((dest/"data/runs.json.gz").is_file())

    def test_refuses_stale_or_unchanged_publication(self):
        repo=self.root/"repo"
        repo.mkdir()
        b=branch_data.Branch(repo)
        frame=branch_data.pack(self.files)
        with patch.object(b,"tip",return_value="a"*40), patch.object(b,"read",return_value=frame), patch.object(b,"git") as git:
            with self.assertRaisesRegex(ValueError,"advanced"):
                b.publish(frame,"b"*40)
            self.assertEqual(b.publish(frame,"a"*40),"a"*40)
            git.assert_not_called()

    def test_publish_reuses_validated_report_and_keeps_logical_noop(self):
        files = self.runs_files(self.public_document())
        literal = branch_data.pack(files)
        compact = branch_data.pack(files, stage=1)
        repo = self.root / "repo"
        repo.mkdir()
        branch = branch_data.Branch(repo)
        expected = "a" * 40
        with patch.object(branch, "tip", return_value=expected), \
             patch.object(branch, "read", return_value=literal), \
             patch.object(branch, "git") as git, \
             patch.object(branch_data, "verified_asset_identity",
                          wraps=branch_data.verified_asset_identity) as decode:
            inspect = Mock()
            self.assertEqual(branch.publish(literal, expected, inspect_runs=inspect), expected)
            inspect.assert_called_once_with(json.loads(files["runs.json"]))
            self.assertEqual(decode.call_count, 1)
            decode.reset_mock()
            inspect.reset_mock()
            self.assertEqual(branch.publish(compact, expected, inspect_runs=inspect), expected)
            inspect.assert_called_once_with(json.loads(files["runs.json"]))
            self.assertEqual(decode.call_count, 2)
            git.assert_not_called()
            broken = bytearray(gzip.decompress(literal))
            broken[-2] ^= 1
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                branch.publish(gzip.compress(broken), expected, inspect_runs=inspect)
            git.assert_not_called()

    def test_verified_identity_compares_logical_assets_not_transport(self):
        files = self.runs_files(self.public_document())
        expected = tuple((name, len(files[name]), branch_data.digest(files[name]))
                         for name in branch_data.ASSETS)
        for stage in (0, 1):
            frame = branch_data.pack(files, stage=stage)
            with patch.object(branch_data, "_unpack", wraps=branch_data._unpack) as decode:
                self.assertEqual(branch_data.verified_asset_identity(frame), expected)
                self.assertFalse(decode.call_args.kwargs["retain_assets"])
            changed = dict(files, **{"history.json": b'{"changed":true}\n'})
            self.assertNotEqual(branch_data.verified_asset_identity(
                branch_data.pack(changed, stage=stage)), expected)
            corrupt = bytearray(gzip.decompress(frame))
            corrupt[-2] ^= 1
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                branch_data.verified_asset_identity(gzip.compress(corrupt))
            with self.assertRaisesRegex(ValueError, "trailing"):
                branch_data.verified_asset_identity(gzip.compress(gzip.decompress(frame) + b"x"))

    def test_v2_identity_and_report_do_not_materialize_expanded_bytes(self):
        files = self.runs_files(self.public_document())
        frame = branch_data.pack(files, stage=1)
        expected = branch_data.verified_asset_identity(frame)
        report = branch_data.unpack_report(frame)
        self.assertEqual(json.loads(gzip.decompress(frame).split(b"\n",1)[0])["schema"],
                         branch_data.SCHEMA_V2)
        with patch.object(branch_data, "canonical", side_effect=AssertionError("full report")):
            self.assertEqual(branch_data.verified_asset_identity(frame), expected)
            self.assertEqual(branch_data.unpack_report(frame), report)

    def test_readonly_report_decodes_once_and_checks_all_assets(self):
        files = self.runs_files(self.public_document())
        for stage in (0, 1):
            with self.subTest(stage=stage):
                frame = branch_data.pack(files, stage=stage)
                with patch.object(branch_data.json, "loads", wraps=json.loads) as loads:
                    report = branch_data.unpack_report(frame)
                    self.assertEqual(loads.call_count, len(branch_data.ASSETS) + 1)
                self.assertEqual(report, json.loads(files["runs.json"]))
                raw = bytearray(gzip.decompress(frame))
                raw[-2] ^= 1
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    branch_data.unpack_report(gzip.compress(raw))
                with self.assertRaisesRegex(ValueError, "trailing"):
                    branch_data.unpack_report(gzip.compress(gzip.decompress(frame) + b"x"))

    def test_v2_pack_never_parses_a_whole_asset(self):
        files = self.runs_files(self.public_document())
        largest = []
        real_loads = json.loads

        def tracked(value, *args, **kwargs):
            largest.append(len(value))
            return real_loads(value, *args, **kwargs)

        with patch.object(branch_data.json, "loads", side_effect=tracked):
            frame = branch_data.pack(files, stage=1)
        # The transport decision decodes bounded fragments and single sample
        # rows; it never materializes the complete runs document.
        self.assertLess(max(largest), len(files["runs.json"]))
        self.assertEqual(branch_data.unpack(frame), files)

    def test_v2_pack_rejects_unreadable_logical_asset(self):
        document = self.public_document()
        for run in document["runs"]:
            for row in run["samples"]:
                row["payload"] = "x" * 4000
        files = self.runs_files(document)
        frame = branch_data.pack(files, stage=1)
        transported = len(gzip.decompress(frame))
        self.assertLess(transported, len(files["runs.json"]))
        with patch.object(branch_data, "MAX_DECODED", transported):
            with self.assertRaisesRegex(ValueError, "logical asset limit"):
                branch_data.pack(files, stage=1)

    def test_site_validation_reuses_the_decoded_report_and_checks_staged_text(self):
        site = self.root / "site"
        shutil.copytree(SITE, site, ignore=shutil.ignore_patterns("data"))
        report = {"schema": site_build.SCHEMA, "runs": [{"id": "real", "samples": []}]}
        files = dict(self.files, **{"runs.json": branch_data.canonical(report)})
        branch_data.restore(branch_data.pack(files), site)
        with (patch.object(public_validation, "_check_report", return_value=1) as neutral,
              patch.object(run_storage, "read", wraps=run_storage.read) as read,
              patch.object(site_build, "check_container_image_ids") as images,
              patch.object(site_build, "check_fork_provenance") as fork,
              patch.object(site_build, "check_mapping_snapshot") as mapping):
            self.assertEqual(site_build.validate_public_site(site), 1)
            read.assert_called_once_with(site)
            decoded = neutral.call_args.args[1]
            self.assertIs(mapping.call_args.args[1], decoded)
            self.assertIs(fork.call_args.args[1], decoded["runs"][0])
            images.assert_called_once_with(site)
            neutral.side_effect = ValueError("neutral rejection")
            images.reset_mock()
            with self.assertRaisesRegex(ValueError, "neutral rejection"):
                site_build.validate_public_site(site)
            images.assert_not_called()
            neutral.side_effect = None
            report["runs"][0]["id"] = "bad/id"
            run_storage.write_bytes(site, branch_data.canonical(report))
            with self.assertRaisesRegex(ValueError, "invalid public run identifier"):
                site_build.validate_public_site(site)
            report["runs"][0]["id"] = "real"
            report["runs"][0]["description"] = "reference-based"
            run_storage.write_bytes(site, branch_data.canonical(report))
            neutral.reset_mock()
            with self.assertRaisesRegex(ValueError, "classification in public run snapshot"):
                site_build.validate_public_site(site)
            neutral.assert_not_called()

    def test_prepare_streams_assets_instead_of_retaining_the_full_dict(self):
        site = self.root / "prepare-site"
        (site / "data").mkdir(parents=True)
        for name, value in self.files.items():
            (site / "data" / name).write_bytes(value)

        class Live(bytes):
            alive = 0
            peak = 0

            def __new__(cls, value):
                instance = super().__new__(cls, value)
                cls.alive += 1
                cls.peak = max(cls.peak, cls.alive)
                return instance

            def __del__(self):
                type(self).alive -= 1

        real = Path.read_bytes

        def tracked(path):
            return Live(real(path))

        from assembler_bench import public_vocabulary
        for stage in (0, 1):
            Live.alive = Live.peak = 0
            with self.subTest(stage=stage), \
                 patch.object(site_build, "validate_public_site"), \
                 patch.object(public_vocabulary, "scan_tree", return_value={}), \
                 patch.object(Path, "read_bytes", tracked):
                frame = branch_data.prepare(site, stage=stage)
            # Only the runs document needed by the v2 transport may remain
            # resident; every other asset is streamed in bounded chunks.
            self.assertLessEqual(Live.peak, 1)
            self.assertEqual(frame, branch_data.pack(self.files, stage=stage))

    def test_prepare_and_pack_do_not_materialize_the_transport(self):
        files = self.runs_files(self.public_document())
        expected_pack = branch_data.pack(files, stage=1)
        with patch.object(branch_data, "canonical",
                          side_effect=AssertionError("materialized transport")), \
             patch.object(branch_data, "_encode_runs_to",
                          side_effect=AssertionError("materialized transport")):
            self.assertEqual(branch_data.pack(files, stage=1), expected_pack)
        site = self.root / "transport-site"
        (site / "data").mkdir(parents=True)
        for name, value in files.items():
            (site / "data" / name).write_bytes(value)
        from assembler_bench import public_vocabulary
        with patch.object(site_build, "validate_public_site"), \
             patch.object(public_vocabulary, "scan_tree", return_value={}):
            expected_prepare = branch_data.prepare(site, stage=1)
        self.assertEqual(expected_prepare, expected_pack)
        with patch.object(branch_data, "canonical",
                          side_effect=AssertionError("materialized transport")), \
             patch.object(branch_data, "_encode_runs_to",
                          side_effect=AssertionError("materialized transport")), \
             patch.object(site_build, "validate_public_site"), \
             patch.object(public_vocabulary, "scan_tree", return_value={}):
            self.assertEqual(branch_data.prepare(site, stage=1), expected_prepare)

    def test_transport_spool_failure_publishes_no_frame(self):
        files = self.runs_files(self.public_document())
        real = tempfile.TemporaryFile
        created = []

        class Failing:
            def __init__(self, inner):
                self.inner = inner
                self.written = 0

            def write(self, data):
                if self.written + len(data) > 8:
                    raise OSError("injected spool failure")
                self.written += len(data)
                return self.inner.write(data)

            def __getattr__(self, name):
                return getattr(self.inner, name)

        def factory():
            inner = real()
            created.append(inner)
            return Failing(inner)

        site = self.root / "spool-site"
        (site / "data").mkdir(parents=True)
        for name, value in files.items():
            (site / "data" / name).write_bytes(value)
        from assembler_bench import public_vocabulary
        with patch.object(branch_data.tempfile, "TemporaryFile", side_effect=factory):
            with self.assertRaisesRegex(OSError, "spool failure"):
                branch_data.pack(files, stage=1)
            with patch.object(site_build, "validate_public_site"), \
                 patch.object(public_vocabulary, "scan_tree", return_value={}):
                with self.assertRaisesRegex(OSError, "spool failure"):
                    branch_data.prepare(site, stage=1)
        self.assertTrue(created)
        self.assertTrue(all(inner.closed for inner in created))

    def test_prepare_matches_pack_for_literal_and_transported_assets(self):
        files = self.runs_files(self.public_document())
        site = self.root / "prepare-roundtrip"
        (site / "data").mkdir(parents=True)
        for name, value in files.items():
            (site / "data" / name).write_bytes(value)
        from assembler_bench import public_vocabulary
        for stage in (0, 1):
            with self.subTest(stage=stage), \
                 patch.object(site_build, "validate_public_site"), \
                 patch.object(public_vocabulary, "scan_tree", return_value={}):
                frame = branch_data.prepare(site, stage=stage)
            self.assertEqual(frame, branch_data.pack(files, stage=stage))
            self.assertEqual(branch_data.unpack(frame), files)

    def test_prepare_validates_every_asset_before_packing(self):
        site = self.root / "prepare-invalid"
        (site / "data").mkdir(parents=True)
        for name, value in self.files.items():
            (site / "data" / name).write_bytes(value)
        (site / "data" / "history.json").write_bytes(b"{not json")
        from assembler_bench import public_vocabulary
        with patch.object(site_build, "validate_public_site"), \
             patch.object(public_vocabulary, "scan_tree", return_value={}):
            with self.assertRaises(ValueError):
                branch_data.prepare(site)

    def test_restore_does_not_materialize_unpacked_assets(self):
        for stage in (0, 1):
            with self.subTest(stage=stage):
                # Exercise the v2 reference expansion as well as the literal
                # frame: neither may route through the materializing unpack
                # or a whole-asset gzip.compress copy.
                files = (self.runs_files(self.public_document()) if stage
                         else self.files)
                frame = branch_data.pack(files, stage=stage)
                site = self.root / ("site%d" % stage)
                site.mkdir()
                with patch.object(branch_data, "unpack",
                                   side_effect=AssertionError("materialized")) as unpack, \
                     patch.object(gzip, "compress",
                                  side_effect=AssertionError("materialized")) as compress:
                    branch_data.restore(frame, site)
                unpack.assert_not_called()
                compress.assert_not_called()
                for name, value in files.items():
                    path = site / "data" / name
                    actual = (gzip.decompress(
                        path.with_suffix(".json.gz").read_bytes())
                        if name == "runs.json" else path.read_bytes())
                    self.assertEqual(actual, value)

    def test_restore_failure_leaves_no_partial_data(self):
        frame = bytearray(gzip.decompress(branch_data.pack(self.files)))
        frame[-2] ^= 1
        site = self.root / "partial"
        site.mkdir()
        with self.assertRaises(ValueError):
            branch_data.restore(gzip.compress(bytes(frame)), site)
        self.assertFalse((site / "data").exists())

    def test_restore_install_failure_leaves_no_partial_data_and_can_retry(self):
        replace = branch_data.os.replace
        expected = {"runs.json.gz" if n == "runs.json" else n for n in branch_data.ASSETS}
        for stage in (0, 1):
            files = (self.runs_files(self.public_document()) if stage
                     else self.files)
            frame = branch_data.pack(files, stage=stage)
            # Count this transport's replace calls on an uninterrupted restore,
            # then interrupt each one in turn: the inner staged file move and the
            # final directory install are both part of the move phase.
            probe = self.root / ("replace-count-%d" % stage)
            probe.mkdir()
            calls = []

            def count(source, dest, *, calls=calls):
                calls.append(Path(dest))
                return replace(source, dest)

            with patch.object(branch_data.os, "replace", side_effect=count):
                branch_data.restore(frame, probe)
            self.assertTrue(calls)
            for index in range(len(calls)):
                with self.subTest(stage=stage, fail_at=index):
                    site = self.root / ("interrupted-install-%d-%d" % (stage, index))
                    site.mkdir()
                    data = site / "data"
                    seen = []

                    def interrupt(source, dest, *, seen=seen, index=index):
                        seen.append(Path(dest))
                        if len(seen) == index + 1:
                            raise OSError("injected install interruption")
                        return replace(source, dest)

                    with patch.object(branch_data.os, "replace", side_effect=interrupt):
                        with self.assertRaisesRegex(OSError, "install interruption"):
                            branch_data.restore(frame, site)
                    self.assertFalse(data.exists())
                    self.assertEqual(list(site.iterdir()), [])
                    # The caller can retry without retiring a partial public tree.
                    branch_data.restore(frame, site)
                    self.assertEqual({path.name for path in data.iterdir()}, expected)
                    for name, value in files.items():
                        path = data / name
                        actual = (gzip.decompress(path.with_suffix(".json.gz").read_bytes())
                                  if name == "runs.json" else path.read_bytes())
                        self.assertEqual(actual, value)

    def test_restore_preserves_existing_destination(self):
        frame = branch_data.pack(self.files)
        site = self.root / "existing-site"
        site.mkdir()
        data = site / "data"
        data.mkdir()
        marker = data / "marker"
        marker.write_bytes(b"previous data")
        with self.assertRaises(FileExistsError):
            branch_data.restore(frame, site)
        self.assertEqual(marker.read_bytes(), b"previous data")
        marker.unlink()
        data.rmdir()
        data.symlink_to(site / "missing")
        with self.assertRaises(FileExistsError):
            branch_data.restore(frame, site)
        self.assertTrue(data.is_symlink())
        self.assertFalse(data.exists())

    def test_restore_rejects_boolean_transport_stage(self):
        files = self.runs_files(self.public_document())
        raw = gzip.decompress(branch_data.pack(files, stage=1))
        header, assets = raw.split(b"\n", 1)
        document = json.loads(header)
        self.assertEqual(document["schema"], branch_data.SCHEMA_V2)
        document["stage"] = True
        frame = gzip.compress(json.dumps(document).encode() + b"\n" + assets)
        site = self.root / "bad-stage"
        site.mkdir()
        with self.assertRaisesRegex(ValueError, "invalid snapshot transport stage"):
            branch_data.restore(frame, site)
        self.assertFalse((site / "data").exists())

    def test_stream_scanner_survives_tiny_chunk_boundaries(self):
        import io
        from assembler_bench import branch_stream
        document = {"a": [1, 22, 333],
                    "b": "quoted \" and \\ and \n é",
                    "c": {"d": []}}
        raw = json.dumps(document, ensure_ascii=False,
                         separators=(",", ":")).encode()

        class Sink:
            def __init__(self):
                self.parts = []

            def write(self, data):
                self.parts.append(bytes(data))

        for chunk in (1, 2, 3, 7):
            stream = branch_stream.JSONStream(io.BytesIO(raw), chunk=chunk)
            sink = Sink()
            stream.copy_value(sink)
            stream.finish()
            self.assertEqual(b"".join(sink.parts), raw)
            strict = branch_stream.JSONStream(io.BytesIO(raw), chunk=chunk)
            branch_stream.strict_value(strict)
            strict.finish()
            self.assertEqual(
                branch_stream.JSONStream(
                    io.BytesIO(raw), chunk=chunk).read_value(), document)

    def test_stream_scanner_enforces_explicit_value_limits(self):
        import io
        from assembler_bench import branch_stream

        def scanner(raw):
            return branch_stream.JSONStream(io.BytesIO(raw))

        self.assertEqual(scanner(b'"' + b"a" * 6 + b'"').read_string(limit=8),
                         "aaaaaa")
        with self.assertRaisesRegex(branch_stream.StreamError,
                                    "oversized json string"):
            scanner(b'"' + b"a" * 7 + b'"').read_string(limit=8)
        self.assertEqual(scanner(b"12345678").read_value(limit=8), 12345678)
        with self.assertRaisesRegex(branch_stream.StreamError,
                                    "invalid or oversized json value"):
            scanner(b"123456789").read_value(limit=8)

    def test_source_only_pages_build(self):
        src=self.root/"source"
        shutil.copytree(SITE,src,ignore=shutil.ignore_patterns("data"))
        output=self.root/"pages"
        site_build.build(output,src)
        self.assertFalse((output/"bench/data").exists())
        self.assertTrue((output/"bench/branch_data.js").is_file())

    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_browser_one_fetch_and_integrity(self):
        frame=self.root/"frame.gz"
        frame.write_bytes(branch_data.pack(self.files))
        script=r"""
const assert=require("node:assert/strict");
const fs=require("node:fs");
const zlib=require("node:zlib");
const [modulePath,file]=process.argv.slice(1);
const reader=require(modulePath), raw=fs.readFileSync(file);
let calls=0, payload=raw;
async function request(url,opts) {
  calls++;
  assert.equal(url,"https://raw.githubusercontent.com/ottojung/ivanka/benchmark-data/snapshot.gz");
  assert.equal(opts.credentials,"omit");
  assert.equal(opts.redirect,"error");
  return new Response(payload);
}
(async()=>{
  const s=await reader.load(request);
  for(const name of ["runs.json","history.json","mapping-diagnostics.json","assembler-evidence.json","container-image-ids.json","live-fork-attestation.json","resource-policy.json"])
    assert.deepEqual(await s.get(name),{asset:name,values:Array.from({length:60},(_,i)=>i)});
  assert.equal(calls,1);
  const broken=zlib.gunzipSync(raw);
  broken[broken.length-2]^=1;
  payload=zlib.gzipSync(broken);
  const bad=await reader.load(request);
  await assert.rejects(bad.get("resource-policy.json"),/integrity failure/);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        result=subprocess.run(["node","-e",script,str(SITE/"branch_data.js"),str(frame)],
                              capture_output=True,text=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)

    @staticmethod
    def sample(alias, family=None, score=1.0):
        row = {"alias": alias, "score": {"ivanka": score}, "failures": []}
        if family is not None:
            row["family"] = family
        return row

    def runs_files(self, document):
        text = branch_data.canonical(document)
        return {name: (text if name == "runs.json"
                       else (json.dumps({"asset": name}) + "\n").encode())
                for name in branch_data.ASSETS}

    def public_document(self, *, order=None, edit=None, combined_override=None,
                        roster=None):
        synthetic = {"cohort": "synthetic",
                     "samples": [self.sample("H001"),
                                 self.sample("H002", family="adapter_tails")],
                     "roster": roster or []}
        real = {"cohort": "real",
                "samples": [self.sample("R001"), self.sample("R002")],
                "roster": roster or []}
        rows = [{**item, "alias": prefix + "-" + item["alias"],
                 "family": item.get("family", "physical")}
                for prefix, run in (("S", synthetic), ("R", real))
                for item in run["samples"]]
        rows.sort(key=lambda item: item["alias"])
        if order == "reversed":
            rows.reverse()
        if edit:
            edit(rows)
        combined = {"cohort": "combined", "samples": rows,
                    "roster": roster or []}
        if combined_override is not None:
            combined["samples"] = combined_override
        return {"schema": "ivanka.assembler-bench.public.v1",
                "runs": [synthetic, real, combined]}

    def transported_runs(self, frame):
        raw = gzip.decompress(frame)
        end = raw.index(b"\n")
        header = json.loads(raw[:end])
        offset = end + 1
        for name in branch_data.ASSETS:
            entry = header["assets"][name]
            count = entry.get("transport_bytes", entry["bytes"])
            if name == "runs.json":
                return header, json.loads(raw[offset:offset + count])
            offset += count

    def reframe(self, frame, *, header=None, runs=None):
        raw = gzip.decompress(frame)
        end = raw.index(b"\n")
        document = json.loads(raw[:end])
        entries = document["assets"]
        payloads = {}
        offset = end + 1
        for name in branch_data.ASSETS:
            entry = entries[name]
            count = entry.get("transport_bytes", entry["bytes"])
            payloads[name] = raw[offset:offset + count]
            offset += count
        if runs is not None:
            transported = json.loads(payloads["runs.json"])
            runs(transported)
            payloads["runs.json"] = branch_data.canonical(transported)
            entries["runs.json"]["transport_bytes"] = len(payloads["runs.json"])
            entries["runs.json"]["transport_sha256"] = branch_data.digest(
                payloads["runs.json"])
        if header is not None:
            header(document)
        line = json.dumps(document, separators=(",", ":")).encode() + b"\n"
        return gzip.compress(line + b"".join(payloads[name] for name in branch_data.ASSETS),
                             mtime=0)

    def test_reader_generation_skew_is_not_corruption(self):
        files = self.runs_files(self.public_document())
        v1 = branch_data.pack(files)
        v2 = branch_data.pack(files, stage=1)
        self.assertEqual(branch_data.unpack(v1), files)
        self.assertEqual(branch_data.unpack(v2), files)
        # A reader that predates the v2 transport knows only the v1 schema.
        def v1_only(frame):
            with patch.object(branch_data, "SCHEMA_V2",
                              "ivanka.assembler-bench.branch-snapshot.future"):
                return branch_data.unpack(frame)
        self.assertEqual(v1_only(v1), files)
        with self.assertRaises(ValueError):
            v1_only(v2)
        # The current reader classifies a future generation as retryable skew.
        future_stage = self.reframe(v2, header=lambda document: document.update(stage=2))
        future_encoding = self.reframe(
            v2, header=lambda document: document["assets"]["runs.json"].update(
                encoding="combined-samples-reference-v2"))
        unknown_schema = self.reframe(
            v2, header=lambda document: document.update(
                schema="ivanka.assembler-bench.branch-snapshot.v3"))
        for frame in (future_stage, future_encoding, unknown_schema):
            with self.assertRaises(branch_data.UnsupportedSnapshot):
                branch_data.unpack(frame)
        self.assertTrue(issubclass(branch_data.UnsupportedSnapshot, ValueError))
        # A malformed schema is corruption, not a future generation.
        for header in (lambda document: document.pop("schema"),
                       lambda document: document.update(schema=7)):
            with self.assertRaises(ValueError) as caught:
                branch_data.unpack(self.reframe(v2, header=header))
            self.assertNotIsInstance(caught.exception, branch_data.UnsupportedSnapshot)
        # Integrity failures stay corruption, not a version mismatch.
        broken = bytearray(gzip.decompress(v2))
        broken[-2] ^= 1
        with self.assertRaises(ValueError) as caught:
            branch_data.unpack(gzip.compress(broken))
        self.assertNotIsInstance(caught.exception, branch_data.UnsupportedSnapshot)

    def test_v2_combined_references_roundtrip(self):
        files = self.runs_files(self.public_document())
        frame = branch_data.pack(files, stage=1)
        header, transported = self.transported_runs(frame)
        self.assertEqual(header["schema"], branch_data.SCHEMA_V2)
        self.assertEqual(header["stage"], branch_data.TRANSPORT_STAGE)
        entry = header["assets"]["runs.json"]
        self.assertEqual(entry["encoding"], branch_data.COMBINED_ENCODING)
        self.assertLess(entry["transport_bytes"], entry["bytes"])
        self.assertEqual(branch_data.unpack(frame), files)
        self.assertEqual(branch_data.pack(files, stage=1), frame)
        combined = [run for run in transported["runs"]
                    if run["cohort"] == "combined"][0]
        self.assertTrue(all(isinstance(item, str) for item in combined["samples"]))
        for run in transported["runs"]:
            if run["cohort"] != "combined":
                self.assertTrue(all(isinstance(item, dict) for item in run["samples"]))

    def test_v2_inverse_check_does_not_materialize_expanded_bytes(self):
        files = self.runs_files(self.public_document())
        expected = branch_data.pack(files, stage=1)
        canonical = branch_data.canonical

        def prohibit_expanded(document):
            for run in document.get("runs", []):
                if (run.get("cohort") == "combined"
                        and any(isinstance(row, dict) for row in run["samples"])):
                    raise AssertionError("materialized full expanded report")
            return canonical(document)

        with patch.object(branch_data, "canonical", side_effect=prohibit_expanded):
            frame = branch_data.pack(files, stage=1)
        self.assertEqual(frame, expected)
        self.assertEqual(branch_data.unpack(frame), files)

    def test_canonical_inverse_matching_is_exact(self):
        documents = [
            self.public_document(),
            {"runs": [{"samples": [{"name": "é\\n", "values": [1, True, None, -0.0]}]}]},
            {"z": {"b": 1, "a": []}, "a": [1.5e-6, False, "α"]},
            {"empty": {}, "empty_list": []},
        ]
        for document in documents:
            raw = branch_data.canonical(document)
            self.assertTrue(branch_data._canonical_matches(raw, document))
            self.assertFalse(branch_data._canonical_matches(raw[:-1], document))
            self.assertFalse(branch_data._canonical_matches(raw+b" ", document))
            changed = raw.replace(b":", b": ", 1)
            self.assertNotEqual(changed, raw)
            self.assertFalse(branch_data._canonical_matches(changed, document))
            altered = bytearray(raw)
            altered[-2] ^= 1
            self.assertFalse(branch_data._canonical_matches(bytes(altered), document))

    def test_v2_empty_and_single_roster(self):
        roster = [{"id": "ivanka", "cases": ["a"]}]
        files = self.runs_files(self.public_document(roster=roster,
                                                     combined_override=[]))
        frame = branch_data.pack(files, stage=1)
        header, transported = self.transported_runs(frame)
        self.assertEqual(header["schema"], branch_data.SCHEMA_V2)
        combined = [run for run in transported["runs"]
                    if run["cohort"] == "combined"][0]
        self.assertEqual(combined["samples"], [])
        self.assertEqual(combined["roster"], roster)
        self.assertEqual(branch_data.unpack(frame), files)

    def test_v2_roster_multisets_stay_literal(self):
        def roster(prefix, reverse=False):
            items = [{"id": "tool%02d" % index, "cases": [prefix + "-%d" % index]}
                     for index in range(18)]
            return list(reversed(items)) if reverse else items
        synthetic_roster = roster("synthetic")
        real_roster = roster("real", reverse=True)
        combined_roster = [{"id": "tool%02d" % index,
                            "cases": ["real-%d" % index, "synthetic-%d" % index]}
                           for index in reversed(range(18))]
        # Every combined tool has exactly the union multiset of both cohorts.
        for entry in combined_roster:
            index = int(entry["id"][4:])
            self.assertEqual(sorted(entry["cases"]),
                             ["real-%d" % index, "synthetic-%d" % index])
        synthetic = {"cohort": "synthetic", "samples": [self.sample("H001")],
                     "roster": synthetic_roster}
        real = {"cohort": "real", "samples": [self.sample("R001")],
                "roster": real_roster}
        rows = [{**synthetic["samples"][0], "alias": "S-H001",
                 "family": "physical"},
                {**real["samples"][0], "alias": "R-R001", "family": "physical"}]
        rows.sort(key=lambda item: item["alias"])
        document = {"runs": [synthetic, real,
                             {"cohort": "combined", "samples": rows,
                              "roster": combined_roster}]}
        files = self.runs_files(document)
        frame = branch_data.pack(files, stage=1)
        header, transported = self.transported_runs(frame)
        self.assertEqual(header["schema"], branch_data.SCHEMA_V2)
        by_cohort = {run["cohort"]: run for run in transported["runs"]}
        self.assertEqual(by_cohort["synthetic"]["roster"], synthetic_roster)
        self.assertEqual(by_cohort["real"]["roster"], real_roster)
        self.assertEqual(by_cohort["combined"]["roster"], combined_roster)
        self.assertEqual(branch_data.unpack(frame), files)

    def test_streaming_transport_matches_materialized_outcomes(self):
        base = self.public_document()

        def edited(change):
            document = json.loads(json.dumps(base))
            change(document)
            return document

        def append_literal(document):
            row = json.loads(json.dumps(document["runs"][2]))
            row["samples"][0]["score"]["ivanka"] = 0.5
            document["runs"].append(row)

        def unknown_reference(document):
            document["runs"][2]["samples"][0] = "R-NOPE"

        def unknown_reference_after_convertible(document):
            row = json.loads(json.dumps(document["runs"][2]))
            row["samples"][0] = "R-NOPE"
            document["runs"].append(row)

        def known_string_reference(document):
            document["runs"][2]["samples"][0] = "R-R001"

        def duplicate_source(document):
            document["runs"][1]["samples"].append(
                dict(document["runs"][1]["samples"][0]))

        def missing_combined_samples(document):
            document["runs"][2].pop("samples")

        def scalar_combined_samples(document):
            document["runs"][2]["samples"] = 7

        cases = {
            "public": base,
            "reversed": self.public_document(order="reversed"),
            "literal-row": edited(append_literal),
            "unknown-reference": edited(unknown_reference),
            "unknown-after-convertible": edited(unknown_reference_after_convertible),
            "known-string-reference": edited(known_string_reference),
            "duplicate-source": edited(duplicate_source),
            "missing-combined-samples": edited(missing_combined_samples),
            "scalar-combined-samples": edited(scalar_combined_samples),
            "empty-combined": self.public_document(combined_override=[]),
            "no-combined": {"runs": [{"cohort": "real", "samples": [
                self.sample("R001")]}]},
            "no-runs": {"schema": "x"},
        }
        for label, document in cases.items():
            with self.subTest(label=label):
                files = self.runs_files(document)

                def outcome(files=files):
                    try:
                        return ("ok", branch_data.pack(files, stage=1))
                    except Exception as error:
                        return ("error", type(error), str(error))

                with patch.object(branch_data, "_encode_runs_stream",
                                  return_value=branch_data._MATERIALIZE):
                    expected = outcome()
                self.assertEqual(outcome(), expected)

        # Non-canonical input falls back rather than guessing an inverse.
        files = self.runs_files(base)
        files["runs.json"] = json.dumps(
            json.loads(files["runs.json"]), indent=1).encode()
        with patch.object(branch_data, "_encode_runs_stream",
                          return_value=branch_data._MATERIALIZE):
            expected = branch_data.pack(files, stage=1)
        self.assertEqual(branch_data.pack(files, stage=1), expected)

    def test_streaming_transport_falls_back_for_noncanonical_text(self):
        top = json.loads(branch_data.canonical(self.public_document()))
        top = {key: top[key] for key in reversed(list(top))}
        nested = json.loads(branch_data.canonical(self.public_document()))
        sample = nested["runs"][0]["samples"][0]
        nested["runs"][0]["samples"][0] = {
            key: sample[key] for key in reversed(list(sample))}
        canonical = branch_data.canonical(self.public_document())
        needle = b'"failures":[]'
        self.assertIn(needle, canonical)
        whitespace = canonical.replace(needle, b'"failures": []', 1)

        def check(label, text):
            with self.subTest(label=label):
                files = {name: (text if name == "runs.json"
                                else (json.dumps({"asset": name}) + "\n").encode())
                         for name in branch_data.ASSETS}
                frame = branch_data.pack(files, stage=1)
                with patch.object(branch_data, "_encode_runs_stream",
                                  return_value=branch_data._MATERIALIZE):
                    expected = branch_data.pack(files, stage=1)
                # Preserve the historical literal fallback, and never publish
                # a transport that the canonicalizing reader rejects.
                self.assertEqual(frame, expected)
                self.assertEqual(branch_data.unpack(frame), files)

        for label, document in (("top-level", top), ("nested", nested)):
            check(label, json.dumps(document, separators=(",", ":")).encode() + b"\n")
        check("whitespace", whitespace)

    def test_v2_order_only_differences(self):
        # Reversing each source cohort cannot change the derived combined order.
        document = self.public_document()
        document["runs"][0]["samples"].reverse()
        document["runs"][1]["samples"].reverse()
        files = self.runs_files(document)
        frame = branch_data.pack(files, stage=1)
        self.assertEqual(self.transported_runs(frame)[0]["schema"],
                         branch_data.SCHEMA_V2)
        self.assertEqual(branch_data.unpack(frame), files)
        # A non-lexicographic combined order is never guessed; it stays literal.
        files = self.runs_files(self.public_document(order="reversed"))
        frame = branch_data.pack(files, stage=1)
        self.assertEqual(self.transported_runs(frame)[0]["schema"],
                         branch_data.SCHEMA)
        self.assertEqual(branch_data.unpack(frame), files)

    def test_v2_nonreconstructable_row_stays_literal(self):
        document = self.public_document()
        edited = json.loads(json.dumps(document["runs"][2]))
        edited["samples"][0]["score"]["ivanka"] = 0.5
        document["runs"].append(edited)
        files = self.runs_files(document)
        frame = branch_data.pack(files, stage=1)
        header, transported = self.transported_runs(frame)
        self.assertEqual(header["schema"], branch_data.SCHEMA_V2)
        combined = [run for run in transported["runs"]
                    if run["cohort"] == "combined"]
        self.assertTrue(all(isinstance(item, str) for item in combined[0]["samples"]))
        self.assertTrue(all(isinstance(item, dict) for item in combined[1]["samples"]))
        self.assertEqual(branch_data.unpack(frame), files)

    def test_v2_unknown_stage_encoding_and_reference_fail_closed(self):
        files = self.runs_files(self.public_document())
        frame = branch_data.pack(files, stage=1)

        def stage_two(document):
            document["stage"] = 2
        with self.assertRaisesRegex(ValueError,
                                    "unsupported snapshot transport stage"):
            branch_data.unpack(self.reframe(frame, header=stage_two))

        def future_encoding(document):
            document["assets"]["runs.json"]["encoding"] = (
                "combined-samples-reference-v2")
        with self.assertRaisesRegex(ValueError,
                                    "unsupported snapshot transport encoding"):
            branch_data.unpack(self.reframe(frame, header=future_encoding))

        def unknown_reference(document):
            combined = [run for run in document["runs"]
                        if run["cohort"] == "combined"][0]
            combined["samples"][0] = "R-NOPE"
        with self.assertRaisesRegex(ValueError,
                                    "unknown combined sample reference"):
            branch_data.unpack(self.reframe(frame, runs=unknown_reference))

        def invalid_entry(document):
            combined = [run for run in document["runs"]
                        if run["cohort"] == "combined"][0]
            combined["samples"][0] = 7
        with self.assertRaisesRegex(ValueError, "invalid combined sample entry"):
            branch_data.unpack(self.reframe(frame, runs=invalid_entry))

    def test_v2_decoded_budget_counts_transport(self):
        files = self.runs_files(self.public_document())
        frame = branch_data.pack(files, stage=1)
        raw = gzip.decompress(frame)
        with patch.object(branch_data, "MAX_DECODED", len(raw)):
            self.assertEqual(branch_data.pack(files, stage=1), frame)
            self.assertEqual(branch_data.unpack(frame), files)
        with patch.object(branch_data, "MAX_DECODED", len(raw) - 1):
            with self.assertRaisesRegex(ValueError, "decoded limit"):
                branch_data.pack(files, stage=1)
            with self.assertRaisesRegex(ValueError, "decoded snapshot size"):
                branch_data.unpack(frame)

    @unittest.skipUnless(shutil.which("node"), "Node.js unavailable")
    def test_browser_v2_expands_combined_samples(self):
        files = self.runs_files(self.public_document())
        v2, v1 = self.root/"v2.gz", self.root/"v1.gz"
        v2.write_bytes(branch_data.pack(files, stage=1))
        v1.write_bytes(branch_data.pack(files))
        script = r"""
const assert=require("node:assert/strict");
const fs=require("node:fs");
const [modulePath,v2Path,v1Path]=process.argv.slice(1);
const reader=require(modulePath);
function fetcher(file){const raw=fs.readFileSync(file);return async()=>new Response(raw);}
(async()=>{
  const v2=await reader.load(fetcher(v2Path));
  const v1=await reader.load(fetcher(v1Path));
  for(const name of ["runs.json","history.json","resource-policy.json"])
    assert.deepEqual(await v2.get(name),await v1.get(name));
})().catch(e=>{console.error(e);process.exitCode=1});
"""
        result = subprocess.run(["node", "-e", script,
                                 str(SITE/"branch_data.js"), str(v2), str(v1)],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
