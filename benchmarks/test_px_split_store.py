"""PX admission accepts a podman store on another filesystem than the PX root (Dec 23 2026 layout)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from assembler_bench import exploratory_space
from assembler_bench import px_cohort_scheduler as sched


class SplitStore(unittest.TestCase):
    def test_store_on_another_filesystem_is_admitted(self):
        with tempfile.TemporaryDirectory() as folder:
            root, store, workspace = (Path(folder) / name for name in ("root", "store", "ws"))
            for path in (root, store, workspace):
                path.mkdir()
            registry = {"policy": {"dedicated_image_store_root": str(store.resolve()),
                                   "frozen_seven_manifest_sha256": "f" * 64}}
            baseline = {"schema": "ivanka.exploratory.storage-baseline.v1",
                        "root": str(root.resolve()), "image_store": str(store.resolve()),
                        "workspace": str(workspace.resolve()),
                        "frozen_manifest_sha256": "f" * 64, "active_job": None}
            real = Path.stat

            def stat(path, *args, **kwargs):
                info = real(path, *args, **kwargs)
                if Path(path).resolve() == store.resolve():
                    fields = list(info)
                    fields[2] = info.st_dev + 1  # another device
                    return os.stat_result(fields)
                return info

            with mock.patch.object(Path, "stat", stat):
                with self.assertRaises(ValueError):  # pinned module keeps its rule
                    exploratory_space.admit_reserve(
                        registry, baseline, root, store, workspace, 1 << 20)
                admitted = sched._admit_split_store(
                    registry, baseline, root, store, workspace, 1 << 20)
            self.assertEqual(admitted["admitted_reservation_bytes"], 1 << 20)
            # A missing directory is still refused.
            with self.assertRaises(ValueError):
                sched._admit_split_store(
                    registry, baseline, root, store / "missing", workspace, 1)
            # A wrong identity is still refused.
            with self.assertRaises(ValueError):
                sched._admit_split_store(
                    registry, dict(baseline, active_job="x"), root, store, workspace, 1)


if __name__ == "__main__":
    unittest.main()
