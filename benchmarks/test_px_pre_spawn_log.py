"""Local launch preparation must not strand durable ownership."""
import errno
import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from benchmarks.assembler_bench.exploratory_runtime import launch


class PXPreSpawnLogTests(unittest.TestCase):
    def test_log_failure_precedes_ownership_and_spawn(self):
        for failure in (errno.ENOSPC, errno.EEXIST):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                argv = ["podman", "run", "image"]
                original_open = Path.open

                def open_path(path, mode="r", *args, failure=failure,
                              original_open=original_open, **kwargs):
                    if mode == "xb" and path.suffix == ".log":
                        raise OSError(failure, os.strerror(failure))
                    return original_open(path, mode, *args, **kwargs)

                with ExitStack() as stack:
                    stack.enter_context(patch.dict(os.environ, {"WATCHDOG_ARMED": "0"}))
                    stack.enter_context(patch.object(launch, "prepare", return_value=(
                        root, {"image_store": str(root / "images")}, {}, {})))
                    stack.enter_context(patch.object(launch.lease, "require_clear"))
                    stack.enter_context(patch.object(launch, "bind_pilot", return_value=(
                        argv, root / "pilot.cid")))
                    stack.enter_context(patch.object(launch.job_temp, "job_temp_dir",
                                                     return_value=root / "tmp"))
                    emitter = stack.enter_context(patch.object(launch.heartbeat, "Emitter"))
                    acquire = stack.enter_context(patch.object(launch.lease, "acquire"))
                    spawn = stack.enter_context(patch.object(launch, "measured_spawn"))
                    stack.enter_context(patch.object(Path, "open", open_path))
                    with self.assertRaises(OSError) as raised:
                        launch.operate(None, None, "test", "pilot", argv, 0)
                    self.assertEqual(raised.exception.errno, failure)
                    emitter.assert_not_called()
                    acquire.assert_not_called()
                    spawn.assert_not_called()

    def test_durable_ownership_still_precedes_spawn(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp)
            argv = ["podman", "run", "image"]
            events = []

            def acquire(*args, **kwargs):
                self.assertEqual(len(list(root.glob("run-*.log"))), 1)
                events.append("acquire")

            def spawn(*args, **kwargs):
                events.append("spawn")
                raise RuntimeError("simulated ambiguous spawn")

            stack.enter_context(patch.dict(os.environ, {"WATCHDOG_ARMED": "0"}))
            stack.enter_context(patch.object(launch, "prepare", return_value=(
                root, {"image_store": str(root / "images")}, {}, {})))
            stack.enter_context(patch.object(launch.lease, "require_clear"))
            stack.enter_context(patch.object(launch, "bind_pilot", return_value=(
                argv, root / "pilot.cid")))
            stack.enter_context(patch.object(launch.job_temp, "job_temp_dir",
                                             return_value=root / "tmp"))
            emitter = stack.enter_context(patch.object(launch.heartbeat, "Emitter"))
            emitter.return_value.before_spawn.side_effect = lambda: events.append("heartbeat")
            stack.enter_context(patch.object(launch.lease, "acquire", side_effect=acquire))
            release = stack.enter_context(patch.object(launch.lease, "release"))
            stack.enter_context(patch.object(launch, "measured_spawn", side_effect=spawn))
            with self.assertRaisesRegex(RuntimeError, "ambiguous spawn"):
                launch.operate(None, None, "test", "pilot", argv, 0)
            self.assertEqual(events, ["heartbeat", "acquire", "spawn"])
            release.assert_not_called()


if __name__ == "__main__":
    unittest.main()
