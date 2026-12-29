"""A full sweep reuses an established result only while every input is unchanged."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import collect_memo
from benchmarks.assembler_bench import version_publication as v


class CollectMemoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.src = self.root / "campaign"
        (self.src / "runs").mkdir(parents=True)
        (self.src / "evidence.txt").write_text("one")
        spec = self.root / "spec.json"
        spec.write_text(json.dumps({"schema": "ivanka.p1.selected-readback.v1", "i": 0}))
        self.ident = v.register("selected", spec, v.digest(spec.read_bytes()), registry=self.root)
        self.ready = self.root / "ready" / (self.ident + ".json")
        self.calls = 0

    def tearDown(self):
        self.tmp.cleanup()

    def adapter(self, req, doc, mixture_registry=None):
        """Reads a file, lists a folder and probes a path that does not exist yet."""
        self.calls += 1
        evidence = (self.src / "evidence.txt").read_text()
        runs = sorted(p.name for p in (self.src / "runs").iterdir())
        late = (self.src / "late.txt").exists()
        version = v.version("ivanka", "a" * 40, "1" * 64)
        named = ([(len(evidence), evidence)] + [(100 + i, r) for i, r in enumerate(runs)]
                 + ([(200, "late")] if late else []))
        for number, name in named:
            version["cases"].append(v.case(f"H{number:03d}", "adapter_tails", "synthetic",
                                           v.digest(name.encode()), {"status": "success",
                                                                     "score": 9000},
                                           v.digest(("e" + name).encode())))
        return [version]

    def sweep(self, *, reuse=True, now=None):
        with patch.object(v, "selected_versions", side_effect=self.adapter), \
                patch.object(v, "describe", return_value="a" * 12), \
                patch.object(v, "_epoch", return_value=0), \
                patch.object(collect_memo.time, "time",
                             side_effect=(lambda: now) if now is not None else None,
                             wraps=None if now is not None else collect_memo.time.time):
            v.collect(self.root, reuse=reuse)
        status = json.loads((self.root / "collection-status.json").read_bytes())
        self.assertEqual((status["requests"], status["verified"]), (1, 1))
        return self.ready.read_bytes()

    def settle(self, **kwargs):
        """Replay until one leaves the ready file as it was: that one keeps a memo.

        The first replay writes the file; the merge then normalizes it once
        (an empty attempt list), and the third replay changes nothing.
        """
        memo = self.root / "collect-memo" / (self.ident + ".json.z")
        for _ in range(3):
            out = self.sweep(**kwargs)
            if memo.is_file():
                break
        self.assertTrue(memo.is_file())
        self.calls = 0
        return out

    def test_unchanged_inputs_reuse_the_identical_result(self):
        first = self.sweep()
        # Replays that still change the ready file keep no memo.
        self.assertFalse((self.root / "collect-memo" / (self.ident + ".json.z")).exists())
        self.calls = 0
        settled = self.settle()
        reused = self.sweep()
        self.assertEqual(self.calls, 0)
        self.assertEqual(reused, settled)
        # Without reuse the replay gives the very same ready file.
        self.assertEqual(self.sweep(reuse=False), settled)
        self.assertEqual(self.calls, 1)
        self.assertEqual(json.loads(first)[0]["cases"], json.loads(settled)[0]["cases"])

    def test_targeted_run_always_verifies(self):
        self.settle()
        with patch.object(v, "selected_versions", side_effect=self.adapter):
            v.collect(self.root, request=self.ident, reuse=True)
        self.assertEqual(self.calls, 1)

    def test_changed_file_is_verified_again(self):
        self.settle()
        (self.src / "evidence.txt").write_text("twoo")
        after = json.loads(self.sweep())
        self.assertEqual(self.calls, 1)
        self.assertEqual(len(after[0]["cases"]) + len(after[0].get("other_attempts", [])), 2)

    def test_damaged_or_missing_file_is_caught(self):
        self.settle()
        (self.src / "evidence.txt").unlink()
        with patch.object(v, "selected_versions", side_effect=self.adapter):
            v.collect(self.root, reuse=True)
        self.assertEqual(self.calls, 1)
        status = json.loads((self.root / "collection-status.json").read_bytes())
        self.assertEqual((status["verified"], status["error_total"]), (0, 1))
        self.assertTrue(status["errors"][self.ident]["ready"])
        # The failure leaves no memo, so it is not later taken as verified.
        (self.src / "evidence.txt").write_text("one")
        self.sweep()
        self.assertEqual(self.calls, 2)

    def test_new_entry_in_a_listed_folder_is_verified_again(self):
        self.settle()
        (self.src / "runs" / "r1").write_text("x")
        self.sweep()
        self.assertEqual(self.calls, 1)

    def test_path_that_appears_after_a_probe_is_verified_again(self):
        self.settle()
        (self.src / "late.txt").write_text("x")
        after = json.loads(self.sweep())
        self.assertEqual(self.calls, 1)
        self.assertEqual(len(after[0]["cases"]), 2)

    def test_changed_ready_file_is_verified_again(self):
        self.settle()
        os.utime(self.ready, (1, 1))
        self.sweep()
        self.assertEqual(self.calls, 1)

    def test_changed_collector_code_is_verified_again(self):
        self.settle()
        real = collect_memo._file_digest
        with patch.object(collect_memo, "_file_digest",
                          side_effect=lambda p, c: "0" * 64 if p.endswith("version_publication.py")
                          else real(p, c)):
            self.sweep()
        self.assertEqual(self.calls, 1)

    def test_damaged_memo_means_a_full_verification(self):
        self.settle()
        memo = self.root / "collect-memo" / (self.ident + ".json.z")
        memo.write_bytes(b"not a memo")
        self.sweep()
        self.assertEqual(self.calls, 1)

    def test_every_result_is_replayed_again_within_about_a_day(self):
        start = 1_800_000_000.0
        self.settle(now=start)
        self.sweep(now=start + 3600)
        self.assertEqual(self.calls, 0)
        self.sweep(now=start + collect_memo.RECHECK_SECONDS + collect_memo.SPREAD_SECONDS)
        self.assertEqual(self.calls, 1)

    def test_other_programs_disable_reuse(self):
        def adapter(req, doc, mixture_registry=None):
            self.calls += 1
            import subprocess
            subprocess.run(["true"], check=True)
            return []
        for _ in range(2):
            with patch.object(v, "selected_versions", side_effect=adapter):
                v.collect(self.root, reuse=True)
        self.assertEqual(self.calls, 2)

    def test_recording_restores_the_real_stat(self):
        with collect_memo.recording() as rec:
            os.stat(self.src)
            os.path.exists(self.src / "nothing")
        self.assertIs(os.stat, collect_memo._REAL_STAT)
        self.assertIs(os.lstat, collect_memo._REAL_LSTAT)
        self.assertIn(str(self.src / "nothing"), rec.paths)


if __name__ == "__main__":
    unittest.main()
