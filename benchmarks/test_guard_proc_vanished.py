"""A process that exits while the guard reads /proc is left out of the snapshot.

On a busy host a PID listed by the directory scan is often gone by the time
its stat is read. Kept as a record with an unknown process group, it made
every group-absence proof fail, so a finished COPY build could not prove its
own natural exit and kept its lease. A record that is still present but
unreadable must keep failing closed."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import proc, watchdog


def entry(root, pid, stat=None):
    path = Path(root) / str(pid)
    (path / "ns").mkdir(parents=True)
    (path / "ns" / "pid").touch()
    (path / "cmdline").write_bytes(b"worker")
    (path / "status").write_text("VmRSS:\t100 kB\n")
    (path / "cgroup").write_text("0::/unit\n")
    if stat is not None:
        (path / "stat").write_text(stat)
    return path


def stat_line(pid, pgid, start=1000):
    fields = ["S", "1", str(pgid)] + ["0"] * 16 + [str(start)]
    return f"{pid} (x) " + " ".join(fields) + "\n"


class VanishedEntryTests(unittest.TestCase):
    def test_entry_gone_before_its_stat_is_left_out(self):
        with tempfile.TemporaryDirectory() as root:
            entry(root, 10, stat_line(10, 10))
            gone = entry(root, 11)  # no stat yet

            real = proc._stat

            def vanish(path):
                if path == gone:
                    for child in sorted(path.rglob("*"), reverse=True):
                        child.unlink() if child.is_file() else child.rmdir()
                    path.rmdir()
                    raise FileNotFoundError(str(path / "stat"))
                return real(path)

            with patch.object(proc, "_stat", side_effect=vanish):
                table = proc.snapshot(root)
        self.assertEqual(set(table), {10})
        self.assertFalse(table[10]["structural_unavailable"])

    def test_entry_still_present_but_unreadable_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            entry(root, 11)  # stat missing, but the entry is still there
            table = proc.snapshot(root)
        self.assertTrue(table[11]["structural_unavailable"])
        self.assertIsNone(table[11]["pgid"])

    def test_group_absence_is_proven_when_only_a_vanished_pid_was_listed(self):
        bound = {"pid": 500, "pgid": 500, "fingerprint": [1234, 4026531836]}
        with tempfile.TemporaryDirectory() as root:
            entry(root, 10, stat_line(10, 10))
            gone = entry(root, 11)

            real = proc._stat

            def vanish(path):
                if path == gone:
                    for child in sorted(path.rglob("*"), reverse=True):
                        child.unlink() if child.is_file() else child.rmdir()
                    path.rmdir()
                    raise FileNotFoundError(str(path / "stat"))
                return real(path)

            with patch.object(proc, "_stat", side_effect=vanish):
                table = proc.snapshot(root)
            self.assertTrue(watchdog.group_absence_proven(bound, table))
            # The same PID left behind as an unreadable record still blocks it.
            entry(root, 11)
            self.assertFalse(watchdog.group_absence_proven(bound, proc.snapshot(root)))

    def test_vanished_is_only_true_for_a_missing_entry(self):
        with tempfile.TemporaryDirectory() as root:
            here = entry(root, 12)
            self.assertFalse(proc._vanished(here))
            self.assertTrue(proc._vanished(Path(root) / "13"))


if __name__ == "__main__":
    unittest.main()
