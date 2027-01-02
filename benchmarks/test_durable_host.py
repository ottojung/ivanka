"""The hidden-samples host setup: names, the sample list and the storage settings."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks.durable import host


def sample(folder, name, r1=b"r1", r2=b"r2"):
    path = Path(folder) / name
    path.mkdir(parents=True)
    (path / (name + "_L001_R1_001.fastq.gz")).write_bytes(r1 + name.encode())
    (path / (name + "_L001_R2_001.fastq.gz")).write_bytes(r2 + name.encode())


class HostTest(unittest.TestCase):
    def layout(self, root):
        return host.Layout(Path(root) / "root", Path(root) / "fast", Path(root) / "storage.conf")

    def test_the_samples_get_made_up_names_and_the_real_ones_stay_in_a_private_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples = Path(tmp) / "samples"
            for name in ("101802AMIDI-MidHCV_S94", "115372A-V3-1-V3LOOP_S87", "X_S1"):
                sample(samples, name)
            layout = self.layout(tmp)
            layout.hidden.mkdir(parents=True)
            spec = json.loads(host.hidden_spec(layout, samples).read_text())
            self.assertEqual(sorted(spec["cases"]), ["physical-canary-B001", "physical-canary-B002",
                                                     "physical-canary-B003"])
            names = layout.hidden / "names.tsv"
            self.assertEqual(names.stat().st_mode & 0o777, 0o600)
            self.assertEqual(len(names.read_text().splitlines()), 3)
            for case in spec["cases"].values():
                self.assertTrue(case["reads_dir"].startswith("/workspace/ivanka-hidden/reads/"))
                real = samples / case["reads_dir"].removeprefix("/workspace/ivanka-hidden/reads/")
                self.assertEqual(host.sha256(real / case["r1"]), case["r1_sha256"])
            # Made once: running setup again keeps the names.
            before = host.hidden_spec(layout, samples).read_bytes()
            self.assertEqual(before, (layout.hidden / "spec.json").read_bytes())

    def test_a_sample_without_its_partner_or_two_equal_samples_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples = Path(tmp) / "samples"
            sample(samples, "A_S1")
            (samples / "A_S1" / "A_S1_L001_R2_001.fastq.gz").unlink()
            with self.assertRaises(host.Problem):
                host.find_samples(samples)
        with tempfile.TemporaryDirectory() as tmp:
            samples = Path(tmp) / "samples"
            sample(samples, "A_S1")
            (samples / "B_S2").mkdir()
            for mate in ("R1", "R2"):
                source = samples / "A_S1" / ("A_S1_L001_%s_001.fastq.gz" % mate)
                (samples / "B_S2" / ("B_S2_L001_%s_001.fastq.gz" % mate)).write_bytes(source.read_bytes())
            layout = self.layout(tmp)
            layout.hidden.mkdir(parents=True)
            with self.assertRaises(host.Problem):
                host.hidden_spec(layout, samples)

    def test_the_storage_settings_show_the_fast_store_and_the_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = self.layout(tmp)
            host.write_storage_conf(layout, Path("/data/samples"))
            lines = layout.conf.read_text().splitlines()
            self.assertEqual(lines, ["root=%s" % layout.root,
                                     "rw=%s:%s" % (host.STORE, layout.fast),
                                     "ro=ivanka-hidden/reads:/data/samples"])
            host.write_storage_conf(layout, Path("/data/samples"))  # the same again is fine
            with self.assertRaises(SystemExit):
                host.write_storage_conf(layout, Path("/other"))

    def test_the_tree_holds_the_pinned_storage_settings_and_an_empty_lease_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            layout = self.layout(tmp)
            host.make_tree(layout)
            px = layout.real(host.PX)
            self.assertEqual(host.sha256(px / "storage.conf"), host.STORAGE_CONF_SHA256)
            self.assertEqual((px / ".worker-lease.jsonl").read_bytes(), b"")
            self.assertTrue((px / ".global-worker.lock").exists())
            timer = layout.real(host.TIMER)
            self.assertEqual(timer.read_bytes(), (host.REPO / "benchmarks/inside_container_timing.py").read_bytes())

    def test_the_open_arm_profile_is_the_benchmark_hosts(self):
        self.assertEqual((host.ARM_THREADS, host.ARM_MEMORY), (10, 4_000_000_000))
        self.assertTrue(os.path.isfile(host.NS))


if __name__ == "__main__":
    unittest.main()
