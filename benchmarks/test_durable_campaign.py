"""The durable campaign runs each row once and keeps going through waits."""
import json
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
            "store": "store", "host_root": str(host), "storage_root": str(root)}


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.spec = make_spec(self.tmp.name)
        self.lane_dir = Path(self.spec["storage_root"]) / "c"
        patcher = mock.patch.object(campaign.time, "sleep", lambda s: None)
        patcher.start()
        self.addCleanup(patcher.stop)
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

    def test_classify(self):
        out = Path(self.tmp.name) / "o"
        self.assertEqual(campaign.classify(out, "a", "x controller_terminal", None), "terminal")
        self.assertEqual(campaign.classify(out, "a", "x", None), "not_launched")
        (out / "a" / "result" / "a").mkdir(parents=True)
        (out / "a" / "result" / "a" / "timing.json").write_text("{}")
        self.assertEqual(campaign.classify(out, "a", "", None), "deferred")
        self.assertEqual(campaign.classify(out, "a", "boom", None), "stopped")

    def test_spec_needs_two_disks(self):
        path = Path(self.tmp.name) / "spec.json"
        spec = dict(self.spec, host_root=self.spec["storage_root"])
        path.write_text(json.dumps(spec))
        with self.assertRaises(SystemExit):
            campaign.main([str(path)])


if __name__ == "__main__":
    unittest.main()
