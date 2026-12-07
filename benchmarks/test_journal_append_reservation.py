"""Disk reservation preserves existing bytes, never grants readiness."""
from concurrent.futures import ThreadPoolExecutor
import ctypes
import errno
import json
import os
from pathlib import Path
import resource
import tempfile
import unittest
from unittest.mock import patch

from fail_closed_guard import journal_append as j, lease, watchdog
from fail_closed_guard.errors import GuardExceeded


class JournalAppendTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/"journal"
        self.path.write_bytes(b'{"old": true}\n')

    def test_exact_reservation_does_not_extend_visible_size(self):
        before = self.path.read_bytes()
        with self.path.open("r+b") as stream:
            j.reserve(stream.fileno(), len(before), 65536)
        self.assertEqual(self.path.read_bytes(), before)

    def test_enospc_and_quota_fail_before_first_write(self):
        before = self.path.read_bytes()
        for code in (errno.ENOSPC, errno.EDQUOT):
            with self.subTest(code=code), patch.object(j, "reserve",
                    side_effect=OSError(code, "full")), patch.object(j.os, "write") as write:
                with self.assertRaises(OSError) as caught:
                    j.append(self.path, b'{"new": true}\n')
                self.assertEqual(caught.exception.errno, code)
                write.assert_not_called()
                self.assertEqual(self.path.read_bytes(), before)

    def test_unsupported_reservation_falls_back(self):
        def unsupported(*args):
            ctypes.set_errno(errno.EOPNOTSUPP)
            return -1
        with patch.object(j, "_fallocate", side_effect=unsupported):
            j.append(self.path, b'{"new": true}\n')
        self.assertEqual(len(self.path.read_bytes().splitlines()), 2)

    def test_eintr_reservation_retries(self):
        calls = []
        def interrupt(*args):
            calls.append(args)
            if len(calls)==1:
                ctypes.set_errno(errno.EINTR)
                return -1
            return 0
        with patch.object(j, "_fallocate", side_effect=interrupt):
            j.append(self.path, b'{"new": true}\n')
        self.assertEqual(len(calls), 2)

    def test_concurrent_appends_keep_lines_complete(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda i: j.append(self.path,
                (json.dumps({"i":i, "data":"x"*16000})+"\n").encode()), range(40)))
        rows = [json.loads(line) for line in self.path.read_bytes().splitlines()]
        self.assertEqual(rows[0], {"old":True})
        self.assertEqual({r["i"] for r in rows[1:]}, set(range(40)))
        self.assertEqual(len(rows), 41)

    def test_torn_tail_refused_without_changing_bytes(self):
        before = b'{"old": true}\n{"partial":'
        self.path.write_bytes(before)
        with self.assertRaises(GuardExceeded):
            j.append(self.path, b'{"new": true}\n')
        self.assertEqual(self.path.read_bytes(), before)

    def test_fsize_refused_before_write(self):
        before = self.path.read_bytes()
        with patch.object(j.resource, "getrlimit", return_value=(len(before)+3, resource.RLIM_INFINITY)):
            with self.assertRaises(OSError) as caught:
                j.append(self.path, b'{"new": true}\n')
        self.assertEqual(caught.exception.errno, errno.EFBIG)
        self.assertEqual(self.path.read_bytes(), before)

    def test_real_kernel_fsize_limit_preserves_old_bytes(self):
        before = self.path.read_bytes()
        pid = os.fork()
        if pid == 0:
            resource.setrlimit(resource.RLIMIT_FSIZE, (len(before)+4, len(before)+4))
            try:
                j.append(self.path, b'{"new": true}\n')
            except OSError as exc:
                os._exit(0 if exc.errno==errno.EFBIG else 2)
            os._exit(3)
        _, status = os.waitpid(pid, 0)
        self.assertEqual(os.waitstatus_to_exitcode(status), 0)
        self.assertEqual(self.path.read_bytes(), before)

    def test_partial_io_error_does_not_glue_following_record(self):
        before = self.path.read_bytes()
        real = os.write
        calls = []
        def write(fd, data):
            calls.append(1)
            if len(calls)==1:
                return real(fd,data[:5])
            raise OSError(errno.EIO, "failed")
        with patch.object(j.os, "write", side_effect=write):
            with self.assertRaises(OSError):
                j.append(self.path, b'{"new": true}\n')
        damaged = before+b'{"new'
        self.assertEqual(self.path.read_bytes(), damaged)
        with self.assertRaises(GuardExceeded):
            j.append(self.path, b'{"next": true}\n')
        self.assertEqual(self.path.read_bytes(), damaged)

    def test_short_write_completed_under_lock(self):
        real = os.write
        def short(fd, payload):
            return real(fd, payload[:3])
        with patch.object(j.os, "write", side_effect=short):
            j.append(self.path, b'{"new": true}\n')
        self.assertEqual(self.path.read_bytes(), b'{"old": true}\n{"new": true}\n')

    def test_io_failure_never_truncates_history(self):
        before = self.path.read_bytes()
        with patch.object(j.os, "fsync", side_effect=OSError(errno.EIO, "failed")):
            with self.assertRaises(OSError):
                j.append(self.path, b'{"new": true}\n')
        self.assertEqual(self.path.read_bytes(), before+b'{"new": true}\n')

    def test_symlink_and_fifo_refused(self):
        target = self.root/"link"
        target.symlink_to(self.path)
        with self.assertRaises(OSError):
            j.append(target,b'{}\n')
        fifo = self.root/"fifo"
        os.mkfifo(fifo)
        with self.assertRaises(GuardExceeded):
            j.append(fifo,b'{}\n')

    def test_original_canonical_format_unchanged(self):
        event = {"schema":lease.SCHEMA,"lease":"fixture","state":"active"}
        lease.append(self.root,event)
        self.assertEqual(lease.path(self.root).read_bytes(),
                         (json.dumps(event,sort_keys=True,default=str)+"\n").encode())
        evidence = {"schema":watchdog.SCHEMA,"worker":"fixture","result":"fail_closed"}
        watchdog.append_evidence(self.root,evidence)
        self.assertEqual(watchdog.evidence_path(self.root).read_bytes(),
                         (json.dumps(evidence,sort_keys=True,default=str)+"\n").encode())
