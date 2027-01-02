"""The durable campaign runs each row once and keeps going through waits."""
import json
import shutil
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from benchmarks.durable import campaign


def make_spec(tmp):
    root = Path(tmp) / "slow"
    host = Path(tmp) / "fast"
    (root / "c").mkdir(parents=True)
    host.mkdir()
    (root / "c" / "syn.txt").write_text("a\nb\nc\n")
    (root / "c" / "repl.tsv").write_text("d\tp1\ne\tunknown\n")
    (root / "c" / "done.tsv").write_text("syn\tc\n")
    return {"name": "t", "root": "c", "commit": "0" * 40, "image": "1" * 64,
            "receipt": "/workspace/r.json", "harness": "/workspace/h", "python": "/py",
            "lanes": {"syn": "syn.txt", "repl": "repl.tsv"}, "plans": {"p1": "/workspace/p.json"},
            "store": "store", "store_source": str(Path(tmp) / "fast-store"),
            "host_root": str(host), "storage_root": str(root)}


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.spec = make_spec(self.tmp.name)
        self.lane_dir = Path(self.spec["storage_root"]) / "c"
        patcher = mock.patch.object(campaign.time, "sleep", lambda s: None)
        patcher.start()
        self.addCleanup(patcher.stop)
        # Every image is on GitHub Packages unless a test says otherwise.
        published = mock.patch("benchmarks.durable.images.published", return_value=True)
        self.published = published.start()
        self.addCleanup(published.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_rows_and_done(self):
        self.assertEqual(list(campaign.rows(self.spec, "repl")), [("d", "p1"), ("e", "unknown")])
        self.assertEqual(campaign.done_elsewhere(self.spec), {("syn", "c")})

    def run_lane(self, lane, outcomes):
        calls = []

        def fake_attempt(spec, lane, case, plan, n):
            (self.lane_dir / lane / ("%s-try%d" % (case, n))).mkdir(parents=True)
            calls.append((case, n))
            return outcomes[(case, n)], 0, "/workspace/c/%s/%s-try%d" % (lane, case, n)

        with mock.patch.object(campaign, "attempt", fake_attempt), \
                mock.patch.object(campaign, "published", lambda s, o: ("published", "ok")):
            campaign.run_lane(self.spec, lane, campaign.done_elsewhere(self.spec))
        return calls

    def test_waits_count_nothing_and_rows_finish_once(self):
        outcomes = {("a", 1): "not_launched", ("a", 2): "terminal",
                    ("b", 1): "deferred", ("b", 2): "stopped"}
        calls = self.run_lane("syn", outcomes)
        self.assertEqual(calls, [("a", 1), ("a", 2), ("b", 1), ("b", 2)])
        self.assertTrue((self.lane_dir / "syn" / "a.done").exists())
        self.assertTrue((self.lane_dir / "syn" / "b.review").exists())
        # A restart never measures a finished or reviewed row again.
        self.assertEqual(self.run_lane("syn", {}), [])

    def test_restart_skips_existing_attempt_folders(self):
        (self.lane_dir / "syn" / "a-try1").mkdir(parents=True)
        calls = self.run_lane("syn", {("a", 2): "terminal", ("b", 1): "terminal"})
        self.assertEqual(calls, [("a", 2), ("b", 1)])

    def test_harness_fault_retries(self):
        n = []

        def fake_attempt(spec, lane, case, plan, k):
            (self.lane_dir / lane / ("%s-try%d" % (case, k))).mkdir(parents=True)
            n.append(k)
            if k == 1:
                raise RuntimeError("the janitor moved a fast copy during the run")
            return "terminal", 0, "x"

        with mock.patch.object(campaign, "attempt", fake_attempt):
            campaign.run_lane(self.spec, "repl", set())
        self.assertEqual(n, [1, 2])
        self.assertTrue((self.lane_dir / "repl" / "d.done").exists())
        self.assertTrue((self.lane_dir / "repl" / "e.review").exists())

    def test_host_interrupted_calibration_row_is_measured_again(self):
        def fake_attempt(spec, lane, case, plan, k):
            (self.lane_dir / lane / ("%s-try%d" % (case, k))).mkdir(parents=True)
            out = "/workspace/c/%s/%s-try%d/run" % (lane, case, k)
            seal = campaign.real_of_logical(spec, out) / case / "result" / case
            seal.mkdir(parents=True)
            error = {1: "watchdog_failed", 2: "heartbeat_stale"}.get(k, "wall_limit")
            candidate = {"error": error, "exit_code": None}
            sealed = {"candidate": candidate}
            if k == 3:  # killed from outside: SIGKILL, no OOM in its own accounting
                sealed = {"candidate": {
                    "status": "failed", "exit_code": 137, "score": None,
                    "error": "FileNotFoundError: timing.json", "peak_sampled_rss_bytes": 400_000_000,
                    "teardown": {"absence_proof": {"checked_at_utc": "2026-12-25T23:19:56Z"}},
                    "kernel_accounting": {"status": "complete",
                                          "resource_profile": {"memory_bytes": 4_000_000_000},
                                          "cgroup": {"memory.events": "oom 0\noom_kill 0"}}},
                    "guard": {"peak_rss": 400_000_000, "deadline_utc": 1798243157.0}}
            (seal / "terminal_evidence.json").write_text(json.dumps(sealed))
            return "terminal", 0, out

        with mock.patch.object(campaign, "attempt", fake_attempt):
            campaign.run_lane(self.spec, "repl", set())
        # Three host interruptions rerun; the candidate's own limit counts.
        self.assertEqual((self.lane_dir / "repl" / "d.done").read_text(),
                         "/workspace/c/repl/d-try4/run\n")
        self.assertFalse(campaign.interrupted(self.spec, "x", "d"))

    def test_fifth_harness_fault_leaves_the_arm_unavailable(self):
        launched = []

        def fake_attempt(spec, lane, case, plan, k):
            (self.lane_dir / lane / ("%s-try%d" % (case, k))).mkdir(parents=True)
            launched.append((case, k))
            out = "/workspace/c/%s/%s-try%d/run" % (lane, case, k)
            seal = campaign.real_of_logical(spec, out) / case / "result" / case
            seal.mkdir(parents=True)
            (seal / "terminal_evidence.json").write_text(json.dumps(
                {"candidate": {"error": "watchdog_failed", "exit_code": None}}))
            return "terminal", 0, out

        with mock.patch.object(campaign, "attempt", fake_attempt):
            with mock.patch.object(campaign, "GRANT_BOUND", 3):
                campaign.run_lane(self.spec, "repl", set())
                # A restart remembers the faults already recorded.
                (self.lane_dir / "repl" / "d.review").unlink()
                (self.lane_dir / "repl" / "d.faults").write_text("1\n2\n")
                campaign.run_lane(self.spec, "repl", set())
        d = [k for case, k in launched if case == "d"]
        self.assertEqual(d, [1, 2, 3, 4])
        self.assertFalse((self.lane_dir / "repl" / "d.done").exists())
        self.assertIn("infrastructure_unavailable",
                      (self.lane_dir / "repl" / "d.review").read_text())

    def test_waiting_for_capacity_never_uses_up_tries(self):
        n = []

        def fake_attempt(spec, lane, case, plan, k):
            (self.lane_dir / lane / ("%s-try%d" % (case, k))).mkdir(parents=True)
            n.append((case, k))
            if case == "d" and k <= campaign.MAX_TRIES + 5:
                return "deferred" if k % 2 else "not_launched", 2, "x"
            return "terminal", 0, "x"

        with mock.patch.object(campaign, "attempt", fake_attempt), \
                mock.patch.object(campaign, "published", return_value=("published", "ok")):
            campaign.run_lane(self.spec, "repl", set())
        self.assertIn(("d", campaign.MAX_TRIES + 6), n)
        self.assertTrue((self.lane_dir / "repl" / "d.done").exists())

    def test_classify(self):
        out = Path(self.tmp.name) / "o"
        self.assertEqual(campaign.classify(out, "a", "x controller_terminal", None), "terminal")
        self.assertEqual(campaign.classify(out, "a", "x", None), "not_launched")
        (out / "a" / "result" / "a").mkdir(parents=True)
        (out / "a" / "result" / "a" / "timing.json").write_text("{}")
        self.assertEqual(campaign.classify(out, "a", "", None), "deferred")
        self.assertEqual(campaign.classify(out, "a", "boom", None), "stopped")

    def test_calibration_rows_register_the_candidate(self):
        (Path(self.spec["storage_root"]) / "c" / "runner.py").write_text("x")
        (Path(self.spec["storage_root"]) / "r.json").write_text("{}")
        argv = campaign.campaign_argv(self.spec, "d", "p1", "o", "/workspace/c/out")
        self.assertIn("--calibration-plan", argv)
        self.assertIn("--register-core-version", argv)
        self.assertNotIn("--register-calibration-version", argv)
        self.spec["retained_image"] = True
        argv = campaign.campaign_argv(self.spec, "d", "p1", "o", "/workspace/c/out")
        self.assertIn("--retained-image", argv)
        self.assertNotIn("--register-core-version", argv)

    def test_failed_fast_store_is_not_retried_at_once(self):
        calls = []
        Path(self.spec["store_source"]).mkdir()
        failed = mock.Mock(returncode=1, stdout="", stderr="no such file")
        with mock.patch.object(campaign, "store_refusal", return_value=None), \
                mock.patch.object(campaign, "ns", side_effect=lambda *a, **k: calls.append(a) or failed), \
                mock.patch.dict(campaign.STORE_FAILED, clear=True):
            self.assertFalse(campaign.ensure_store(self.spec))
            self.assertFalse(campaign.ensure_store(self.spec))
        self.assertEqual(len(calls), 1)
        self.assertIn("podman pull", calls[0][1][2])
        self.assertIn("ghcr.io/ottojung/ivanka-benchmark-images:ivanka-111111111111", calls[0][1])

    def test_a_store_is_never_made_from_an_unpublished_image(self):
        Path(self.spec["store_source"]).mkdir()
        self.published.return_value = False
        with mock.patch.object(campaign, "store_refusal", return_value=None), \
                mock.patch.object(campaign, "ns") as ns, \
                mock.patch.dict(campaign.STORE_FAILED, clear=True):
            self.assertFalse(campaign.ensure_store(self.spec))
        ns.assert_not_called()

    def test_a_kept_fresh_candidate_is_published_from_its_store(self):
        src = Path(self.spec["store_source"])
        self.published.return_value = False
        done = mock.Mock(returncode=0, stdout="PUBLISHED", stderr="")
        with mock.patch.object(campaign.subprocess, "run", return_value=done) as run:
            campaign.publish_kept(dict(self.spec, missing_layer_files="/m"), src / "store", ["1" * 64])
        argv = run.call_args.args[0]
        self.assertEqual(argv[1:5], ["-m", "benchmarks.durable.publish_images", str(src / "store"), "1" * 64])
        self.assertEqual(argv[-2:], ["--missing-files", "/m"])
        self.published.return_value = True
        with mock.patch.object(campaign.subprocess, "run") as run:
            campaign.publish_kept(self.spec, src / "store", ["1" * 64])
        run.assert_not_called()

    def test_store_holds_the_parent_image_the_runs_inspect(self):
        src = Path(self.spec["store_source"])
        src.mkdir()
        self.spec["store_images"] = ["2" * 64, "1" * 64]
        self.assertEqual(campaign.store_images(self.spec), ["1" * 64, "2" * 64])
        calls = []
        loaded = mock.Mock(returncode=0, stdout="%s\nsha256:%s\n" % ("1" * 64, "2" * 64), stderr="")
        with mock.patch.object(campaign, "store_refusal", return_value=None), \
                mock.patch.object(campaign, "register_fast"), \
                mock.patch.object(campaign, "ns", side_effect=lambda *a, **k: calls.append(a) or loaded), \
                mock.patch.object(campaign.subprocess, "run"), \
                mock.patch.dict(campaign.STORE_FAILED, clear=True):
            # A store made for the candidate alone is made again with the parent.
            (src / campaign.FAST_MARK).write_text(json.dumps({"image": "1" * 64}))
            self.assertFalse(campaign.store_ready(self.spec))
            self.assertTrue(campaign.ensure_store(self.spec))
            self.assertTrue(campaign.store_ready(self.spec))
        self.assertEqual(len(calls), 1)
        self.assertIn("1" * 64 + "," + "2" * 64, calls[0][1])

    def _store_with_layer(self):
        src = Path(self.spec["store_source"])
        (src / "store").mkdir(parents=True)
        (src / "store" / "keep").write_text("layer")
        (src / campaign.FAST_MARK).write_text(json.dumps({"images": ["9" * 64]}))
        self.spec["store_images"] = ["2" * 64]
        return src

    def _ensure(self, answers, rm=None):
        calls = []
        answers = iter(answers)
        with mock.patch.object(campaign, "store_refusal", return_value=None), \
                mock.patch.object(campaign, "register_fast") as reg, \
                mock.patch.object(campaign, "ns", side_effect=lambda *a, **k: calls.append(a) or next(answers)), \
                mock.patch.object(campaign.subprocess, "run", side_effect=rm) as run, \
                mock.patch.dict(campaign.STORE_FAILED, clear=True):
            ok = campaign.ensure_store(self.spec)
            ready = campaign.store_ready(self.spec)
            failed = dict(campaign.STORE_FAILED)
        return ok, ready, calls, reg, run, failed

    def test_store_that_already_holds_the_images_is_kept(self):
        # A guarded COPY build wrote the candidate into the fast-disk store;
        # the storage root's copy lacks it, so emptying the store would lose it.
        src = self._store_with_layer()
        held = mock.Mock(returncode=0, stdout="held\n", stderr="")
        ok, ready, calls, reg, run, _ = self._ensure([held])
        self.assertTrue(ok)
        self.assertTrue(ready)
        run.assert_not_called()
        self.assertEqual(len(calls), 1)
        self.assertIn("1" * 64 + "," + "2" * 64, calls[0][1])
        self.assertNotIn("podman pull", " ".join(calls[0][1]))
        self.assertTrue((src / "store" / "keep").exists())
        # Registered as the only copy of the candidate, not as cheap to lose.
        self.assertEqual(reg.call_args.kwargs["unique"], "1" * 64)

    def test_store_missing_an_image_is_made_again(self):
        self._store_with_layer()
        missing = mock.Mock(returncode=1, stdout="missing %s 1\n" % ("2" * 64), stderr="")
        loaded = mock.Mock(returncode=0, stdout="%s\n%s\n" % ("1" * 64, "2" * 64), stderr="")
        ok, _, calls, reg, _, _ = self._ensure([missing, loaded],
                                               rm=lambda argv, **k: shutil.rmtree(argv[-1]))
        self.assertTrue(ok)
        self.assertEqual(len(calls), 2)
        self.assertIn("podman pull", " ".join(calls[1][1]))
        self.assertNotIn("unique", reg.call_args.kwargs)

    def test_emptied_store_never_keeps_its_old_mark(self):
        src = self._store_with_layer()
        self.spec["store_images"] = ["9" * 64]
        # The old mark names the image; it is gone from the store.
        (src / campaign.FAST_MARK).write_text(json.dumps({"images": ["1" * 64, "9" * 64]}))
        self.spec["image"] = "8" * 64
        missing = mock.Mock(returncode=1, stdout="missing %s 1\n" % ("8" * 64), stderr="")
        failed_load = mock.Mock(returncode=1, stdout="", stderr="no such image")
        ok, ready, _, _, _, _ = self._ensure([missing, failed_load],
                                             rm=lambda argv, **k: shutil.rmtree(argv[-1]))
        self.assertFalse(ok)
        self.assertFalse((src / campaign.FAST_MARK).exists())
        self.spec["image"] = "1" * 64
        self.assertFalse(campaign.store_ready(self.spec))

    def test_store_check_without_an_answer_empties_nothing(self):
        for answer in (mock.Mock(returncode=125, stdout="missing %s 125\n" % ("1" * 64), stderr="lock"),
                       mock.Mock(returncode=1, stdout="", stderr="storage_ns.sh failed"),
                       mock.Mock(returncode=0, stdout="noise\n", stderr="")):
            with self.subTest(answer=answer.stdout):
                src = Path(self.spec["store_source"])
                if src.exists():
                    shutil.rmtree(src)
                src = self._store_with_layer()
                ok, ready, calls, _, run, failed = self._ensure([answer])
                self.assertFalse(ok)
                self.assertFalse(ready)
                self.assertEqual(len(calls), 1)
                run.assert_not_called()
                self.assertTrue((src / "store" / "keep").exists())
                self.assertIn(("1" * 64, "2" * 64), failed)

    def test_store_must_be_bound_from_another_disk(self):
        src = Path(self.spec["store_source"])
        self.assertIn("not a real directory", campaign.store_refusal(self.spec))
        src.mkdir()
        # The temporary folders are on one disk: the storage root's disk.
        self.assertIn("storage root's disk", campaign.store_refusal(self.spec))
        conf = Path(self.tmp.name) / "storage.conf"
        conf.write_text("root=%s\n" % self.spec["storage_root"])
        real_stat = campaign.os.stat

        def other_disk(path, *a, **k):
            st = real_stat(path, *a, **k)
            if Path(path) == src and not a and not k:
                return os.stat_result((st.st_mode, st.st_ino, st.st_dev + 1, st.st_nlink,
                                       st.st_uid, st.st_gid, st.st_size, 0, 0, 0))
            return st
        with mock.patch.dict(campaign.os.environ, {"IVANKA_STORAGE_CONF": str(conf)}), \
                mock.patch.object(campaign.os, "stat", side_effect=other_disk):
            self.assertIn("rw=store:%s" % src, campaign.store_refusal(self.spec))
            conf.write_text(conf.read_text() + "rw=store:%s\n" % src)
            self.assertIsNone(campaign.store_refusal(self.spec))

    def test_podman_never_runs_without_the_fast_store(self):
        with mock.patch.object(campaign, "ensure_store", return_value=False), \
                mock.patch.object(campaign, "ns") as ns:
            state, rc, out = campaign.attempt(self.spec, "syn", "a", None, 1)
        self.assertEqual(state, "not_launched")
        ns.assert_not_called()
        self.assertFalse((self.lane_dir / "syn" / "a-try1").exists())

    def test_watchdog_must_see_the_same_store(self):
        lease = Path(self.spec["storage_root"]) / "ivanka-exploratory-ten-20261121"
        lease.mkdir()
        self.assertIsNone(campaign.watchdog_refusal(self.spec))
        (lease / ".watchdog-alive.json").write_text(json.dumps({"pid": campaign.os.getpid()}))
        Path(self.spec["store_source"], "store").mkdir(parents=True)
        self.assertIsNotNone(campaign.watchdog_refusal(self.spec))
        same = os.stat(self.tmp.name)
        with mock.patch.object(campaign.os, "stat", return_value=same):
            self.assertIsNone(campaign.watchdog_refusal(self.spec))

    def test_idle_watchdog_is_restarted_onto_a_rebuilt_store(self):
        claims = Path(self.spec["storage_root"]) / "ivanka-exploratory-ten-20261121" / "state" / "parallel-claims"
        claims.mkdir(parents=True)
        (claims / "busy").write_text("")
        self.spec["watchdog_service"] = "/run/s6/w"
        ran = mock.Mock(returncode=0, stdout="", stderr="")
        stale = "the watchdog (pid 7) " + campaign.STALE_STORE
        with mock.patch.object(campaign, "ensure_store", return_value=True), \
                mock.patch.object(campaign, "watchdog_refusal", return_value=stale), \
                mock.patch.object(campaign.subprocess, "run", return_value=ran) as run, \
                mock.patch.object(campaign, "WATCHDOG_RESTARTED", [0.0]):
            # A run still holds a reservation: the watchdog is left alone.
            self.assertEqual(campaign.attempt(self.spec, "syn", "a", None, 1)[0], "not_launched")
            run.assert_not_called()
            (claims / "busy").unlink()
            self.assertEqual(campaign.attempt(self.spec, "syn", "a", None, 2)[0], "not_launched")
            self.assertEqual(run.call_args[0][0][-2:], ["-r", "/run/s6/w"])
            # Not again at once.
            campaign.attempt(self.spec, "syn", "a", None, 3)
            self.assertEqual(run.call_count, 1)

    def test_refusing_watchdog_with_dead_reservations_runs_the_sweep(self):
        # After a container restart the killed runs' reservations stay, the
        # watchdog fails closed on them and never advertises; the campaign runs
        # the runner's own dead-claim sweep instead of waiting forever.
        claims = Path(self.spec["storage_root"]) / "ivanka-exploratory-ten-20261121" / "state" / "parallel-claims"
        claims.mkdir(parents=True)
        dead = "cannot compare the watchdog's image store with ours: gone"
        swept = mock.Mock(returncode=0, stdout="DEAD_CLAIM_SWEEP []\n", stderr="")
        with mock.patch.object(campaign, "ensure_store", return_value=True), \
                mock.patch.object(campaign, "watchdog_refusal", return_value=dead), \
                mock.patch.object(campaign, "ns", return_value=swept) as ns, \
                mock.patch.object(campaign, "DEAD_CLAIM_SWEPT", [0.0]):
            # No reservation: nothing to sweep.
            self.assertEqual(campaign.attempt(self.spec, "syn", "a", None, 1)[0], "not_launched")
            ns.assert_not_called()
            (claims / "dead").write_text("")
            self.assertEqual(campaign.attempt(self.spec, "syn", "a", None, 2)[0], "not_launched")
            argv = ns.call_args[0][1]
            self.assertIn(campaign.SWEEP_CODE, argv)
            self.assertEqual(argv[-1], "/workspace/ivanka-exploratory-ten-20261121")
            # Not again at once, and never a measurement.
            campaign.attempt(self.spec, "syn", "a", None, 3)
            self.assertEqual(ns.call_count, 1)
        self.assertFalse((self.lane_dir / "syn" / "a-try2").exists())

    def test_stale_store_restarts_the_watchdog_and_does_not_sweep(self):
        stale = "the watchdog (pid 7) " + campaign.STALE_STORE
        with mock.patch.object(campaign, "ensure_store", return_value=True), \
                mock.patch.object(campaign, "watchdog_refusal", return_value=stale), \
                mock.patch.object(campaign, "restart_stale_watchdog") as restart, \
                mock.patch.object(campaign, "sweep_dead_claims") as sweep:
            campaign.attempt(self.spec, "syn", "a", None, 1)
        restart.assert_called_once()
        sweep.assert_not_called()

    def test_attempt_leaves_the_harness_folder_to_the_harness(self):
        root = Path(self.spec["storage_root"]) / "c"
        (root / "runner.py").write_text("x")
        (Path(self.spec["storage_root"]) / "r.json").write_text("{}")
        seen = []

        def fake_ns(spec, argv, **kw):
            out = argv[argv.index("--out") + 1]
            seen.append(out)
            # The harness must be able to create its own folder.
            self.assertFalse((root / "syn" / "a-try1" / "run").exists())
            self.assertTrue((root / "syn" / "a-try1").is_dir())
            return mock.Mock(returncode=0)
        with mock.patch.object(campaign, "ensure_store", return_value=True), \
                mock.patch.object(campaign, "watchdog_refusal", return_value=None), \
                mock.patch.object(campaign, "fast_room_gb", return_value=-1), \
                mock.patch.object(campaign, "wait_for_space"), \
                mock.patch.object(campaign, "ns", side_effect=fake_ns):
            state, rc, out = campaign.attempt(self.spec, "syn", "a", None, 1)
        self.assertEqual(seen, ["/workspace/c/syn/a-try1/run"])
        self.assertEqual(out, "/workspace/c/syn/a-try1/run")
        self.assertEqual(state, "not_launched")

    def run_main_with_lanes_that_return_at_once(self, stop):
        path = Path(self.tmp.name) / "spec.json"
        path.write_text(json.dumps(self.spec))
        if stop:
            (self.lane_dir / "STOP").write_text("between attempts\n")
        with mock.patch.object(campaign, "run_lane", lambda spec, lane, skip: None), \
                mock.patch.object(campaign, "done_elsewhere", lambda spec: set()):
            self.assertEqual(campaign.main([str(path)]), 0)
        return (self.lane_dir / "campaign.log").read_text().splitlines()[-1]

    def test_a_stopped_campaign_never_says_its_lanes_finished(self):
        last = self.run_main_with_lanes_that_return_at_once(stop=True)
        self.assertIn("stopped by its STOP file", last)
        self.assertNotIn("all lanes finished", last)

    def test_a_finished_campaign_says_so(self):
        self.assertIn("all lanes finished", self.run_main_with_lanes_that_return_at_once(stop=False))

    def test_spec_needs_two_disks(self):
        path = Path(self.tmp.name) / "spec.json"
        spec = dict(self.spec, host_root=self.spec["storage_root"])
        path.write_text(json.dumps(spec))
        with self.assertRaises(SystemExit):
            campaign.main([str(path)])



class FastDiskTests(unittest.TestCase):
    """Runs work on the fast disk whenever it has room; only finished folders move."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.spec = make_spec(self.tmp.name)
        (Path(self.spec["storage_root"]) / "c" / "runner.py").write_text("x")
        (Path(self.spec["storage_root"]) / "r.json").write_text("{}")

    def test_the_reserve_is_the_spec_s_but_never_under_the_benchmarks_floor(self):
        with mock.patch.object(campaign, "free_gb", return_value=39.0):
            self.assertEqual(campaign.fast_room_gb(self.spec, 2), 39 - 2 - 70)
            self.assertEqual(campaign.fast_room_gb(dict(self.spec, fast_reserve_gb=10), 2), 27)
            self.assertEqual(campaign.fast_room_gb(dict(self.spec, fast_reserve_gb=1, min_free_gb=5), 2), 32)

    def test_every_lane_s_attempt_is_counted_against_the_room(self):
        seen = []
        with mock.patch.object(campaign, "ensure_store", return_value=True), \
                mock.patch.object(campaign, "watchdog_refusal", return_value=None), \
                mock.patch.object(campaign, "fast_room_gb", side_effect=lambda s, need: seen.append(need) or -1), \
                mock.patch.object(campaign, "wait_for_space"), \
                mock.patch.object(campaign, "ns", return_value=mock.Mock(returncode=0)):
            campaign.attempt(dict(self.spec, attempt_gb=3), "syn", "a", None, 1)
        self.assertEqual(seen, [6])

    def test_a_fast_attempt_is_registered_and_kept_before_it_is_read(self):
        calls = []
        with mock.patch.object(campaign, "ensure_store", return_value=True), \
                mock.patch.object(campaign, "watchdog_refusal", return_value=None), \
                mock.patch.object(campaign, "fast_room_gb", return_value=1), \
                mock.patch.object(campaign, "wait_for_space"), \
                mock.patch.object(campaign, "register_live", side_effect=lambda *a: calls.append("register")), \
                mock.patch.object(campaign, "keep", side_effect=lambda *a: calls.append("keep")), \
                mock.patch.object(campaign, "ns_rm", side_effect=lambda *a: calls.append("rm")), \
                mock.patch.object(campaign, "ns", side_effect=lambda *a, **k: calls.append("run") or mock.Mock(returncode=0)):
            campaign.attempt(self.spec, "syn", "a", None, 1)
        self.assertEqual(calls, ["register", "run", "keep", "rm"])

    def test_a_copy_that_differs_is_never_moved_into_place(self):
        out_fast, out_real = Path(self.tmp.name) / "f", Path(self.tmp.name) / "r"
        out_fast.mkdir()
        out_real.mkdir()
        listings = iter([[("run", "d", "")], [("run", "d", ""), ("run/x", "f", "1")]])
        run = mock.Mock(return_value=mock.Mock(returncode=0, stderr=""))
        with mock.patch.object(campaign.subprocess, "run", run), \
                mock.patch.object(campaign, "sizes", side_effect=lambda root: next(listings)):
            with self.assertRaises(RuntimeError):
                campaign.keep(self.spec, out_fast, out_real, "c/syn/a-try1")
        self.assertFalse(any("mv -T" in " ".join(map(str, c.args[0])) for c in run.call_args_list))

    def test_earlier_tries_leave_nothing_behind(self):
        leftover = Path(self.spec["host_root"]) / "c" / "syn" / "a-try1"
        leftover.mkdir(parents=True)
        removed = []
        with mock.patch.object(campaign, "set_aside_or_remove", side_effect=lambda s, p: removed.append(p)):
            campaign.clear_earlier_tries(self.spec, "syn", "a", 2)
        self.assertEqual(removed, [leftover])


class TurnTests(unittest.TestCase):
    """Lanes take freed capacity in the order they began to wait."""

    def test_a_lone_lane_always_may_try(self):
        turns = campaign.Turns()
        self.assertTrue(turns.first("syn-a"))
        self.assertTrue(turns.first("syn-a"))

    def test_a_lane_that_finished_a_row_queues_behind_a_waiting_one(self):
        turns = campaign.Turns()
        turns.wait("repl")
        self.assertFalse(turns.first("syn-b"))
        self.assertTrue(turns.first("repl"))
        turns.leave("repl")
        self.assertTrue(turns.first("syn-b"))

    def test_order_is_the_order_of_waiting(self):
        turns = campaign.Turns()
        for lane in ("phys-a", "repl", "syn-a"):
            turns.wait(lane)
        turns.wait("phys-a")  # waiting again keeps its place
        self.assertEqual([l for l in ("repl", "syn-a", "phys-a") if turns.first(l)], ["phys-a"])
        turns.leave("phys-a")
        self.assertTrue(turns.first("repl"))
        self.assertFalse(turns.first("syn-a"))

    def test_a_lane_running_an_attempt_keeps_its_place_but_blocks_nobody(self):
        turns = campaign.Turns()
        turns.wait("phys-b")       # refused for capacity, first in line
        turns.wait("repl")
        turns.begin("phys-b")      # its next attempt is running for the whole row
        self.assertTrue(turns.first("repl"))
        self.assertFalse(turns.first("syn-a"))
        turns.end("phys-b")        # refused again: back at the head of the line
        self.assertTrue(turns.first("phys-b"))
        self.assertFalse(turns.first("repl"))


class FairLaneTests(CampaignTests):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(campaign, "TURNS", campaign.Turns())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lane_waits_its_turn_without_trying(self):
        campaign.TURNS.wait("repl")  # another lane was refused first
        tried, sleeps = [], []

        def fake_attempt(spec, lane, case, plan, n):
            (self.lane_dir / lane / ("%s-try%d" % (case, n))).mkdir(parents=True)
            tried.append((case, n, len(sleeps)))
            return "terminal", 0, "x"

        def fake_sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) == 3:  # the waiting lane got its slot and left the line
                campaign.TURNS.leave("repl")

        with mock.patch.object(campaign, "attempt", fake_attempt), \
                mock.patch.object(campaign.time, "sleep", fake_sleep), \
                mock.patch.object(campaign, "published", return_value=("published", "ok")):
            campaign.run_lane(self.spec, "syn", set())
        self.assertEqual(sleeps[:3], [campaign.TURN_POLL] * 3)
        self.assertEqual(tried[0], ("a", 1, 3))  # no attempt before its turn
        self.assertFalse(campaign.TURNS.since)  # a finished lane leaves the line

    def test_refused_lane_retries_once_a_reservation_is_released(self):
        claims = [["c1", "c2", "c3"], ["c1", "c2", "c3"], ["c1", "c2"]]
        seen = []

        def fake_claims(spec):
            seen.append(1)
            return claims[min(len(seen) - 1, len(claims) - 1)]

        with mock.patch.object(campaign, "live_claims", fake_claims):
            calls = self.run_lane("syn", {("a", 1): "deferred", ("a", 2): "terminal",
                                          ("b", 1): "terminal"})
        self.assertEqual(calls, [("a", 1), ("a", 2), ("b", 1)])
        self.assertEqual(len(seen), 3)  # one count at the refusal, two while waiting
        self.assertFalse(campaign.TURNS.since)


if __name__ == "__main__":
    unittest.main()
