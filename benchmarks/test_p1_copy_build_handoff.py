from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from scripts import p1_copy_build_handoff as h


class BuildHandoffTests(unittest.TestCase):
    def test_restart_preserves_original_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"state"
            a=h.state_load(path,"a"*64,60,now=lambda:100)
            b=h.state_load(path,"a"*64,60,now=lambda:120)
            self.assertEqual(a,b)
            self.assertEqual(b["expires_utc"],160)
            with self.assertRaises(ValueError):
                h.state_load(path,"b"*64,60)

    def test_exact_claim_and_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            proof=h.claim(root,"a"*64,time.time()+30)
            self.assertEqual(h.claims.read_claim(root),proof)
            with self.assertRaises(ValueError):
                h.claim(root,"b"*64,time.time()+30)
            with self.assertRaises(ValueError):
                h.remove_claim(root,(proof[0],"wrong",proof[2]))
            self.assertTrue((root/h.claims.CLAIM).exists())
            h.remove_claim(root,proof)
            self.assertFalse((root/h.claims.CLAIM).exists())

    def test_prior_reservation_prevents_retry_even_without_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with patch.object(h.terminal,"records",return_value=[{"owner":"copy-"+"a"*16}]):
                self.assertFalse(h.no_reservation(root,"copy-"+"a"*16))

    def test_deadline_does_not_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            proof=h.claim(root,"a"*64,time.time()+60)
            now=[10]
            def sleep(seconds):
                now[0]+=seconds
            self.assertFalse(h.drain(root,proof,15,clock=lambda:now[0],
                monotonic=lambda:now[0],sleep=sleep,probe=lambda _:False))
            h.remove_claim(root,proof)


class LockRetryTests(unittest.TestCase):
    def test_build_waits_for_a_moment_of_shared_use(self):
        calls, slept = [], []
        def build():
            calls.append(1)
            if len(calls) < 3:
                with tempfile.TemporaryDirectory() as tmp, \
                        patch.object(h.co.fcntl, "flock", side_effect=BlockingIOError(11, "busy")):
                    with h.co.shared_lock(tmp):
                        raise AssertionError("lock taken")
            return {"status": "completed"}
        result = h.run_when_unlocked(build, 100, clock=lambda: 10, sleep=slept.append)
        self.assertEqual(result, {"status": "completed"})
        self.assertEqual((len(calls), slept), (3, [1, 1]))

    def test_build_gives_up_at_the_deadline_and_other_errors_pass_through(self):
        def busy():
            with tempfile.TemporaryDirectory() as tmp, \
                    patch.object(h.co.fcntl, "flock", side_effect=BlockingIOError(11, "busy")):
                with h.co.shared_lock(tmp):
                    pass
        with self.assertRaises(BlockingIOError):
            h.run_when_unlocked(busy, 100, clock=lambda: 99.5, sleep=lambda s: None)
        # EAGAIN from anywhere else (the build may have started) is never retried.
        late = []
        def started():
            late.append(1)
            raise BlockingIOError(11, "busy later")
        with self.assertRaises(BlockingIOError):
            h.run_when_unlocked(started, 100, clock=lambda: 10, sleep=lambda s: None)
        self.assertEqual(late, [1])
        def broken():
            raise ValueError("plan differs")
        with self.assertRaises(ValueError):
            h.run_when_unlocked(broken, 100, clock=lambda: 10, sleep=lambda s: None)

    def test_real_lock_is_retried_but_an_error_inside_it_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            other = open(Path(tmp)/".global-worker.lock", "a+")
            h.co.fcntl.flock(other, h.co.fcntl.LOCK_SH)
            calls = []
            def build():
                calls.append(1)
                if len(calls) == 2:
                    h.co.fcntl.flock(other, h.co.fcntl.LOCK_UN)
                with h.co.shared_lock(tmp):
                    return {"status": "completed"}
            self.assertEqual(h.run_when_unlocked(build, 1e12, sleep=lambda s: None),
                             {"status": "completed"})
            self.assertEqual(len(calls), 2)
            other.close()
            inside = []
            def started():
                inside.append(1)
                with h.co.shared_lock(tmp):
                    raise BlockingIOError(11, "inside the build")
            with self.assertRaises(BlockingIOError):
                h.run_when_unlocked(started, 1e12, sleep=lambda s: None)
            self.assertEqual(inside, [1])
