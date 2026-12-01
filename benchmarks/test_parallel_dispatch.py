"""Hermetic tests of immediate foreground dispatch and neutral identity."""
import threading
import unittest
from assembler_bench.parallel_dispatch import Dispatcher, Deferred
from fail_closed_guard.resource_budget import Budget, Request, GIB
from benchmarks.kernel_accounting.profile import ResourceProfile


class ParallelDispatchTests(unittest.TestCase):
    def test_foreground_never_waits_for_background_completion(self):
        budget = Budget(30, 30*GIB, 5*GIB, 2, 10, 5*GIB)
        running = threading.Event()
        entered = threading.Event()
        lock = threading.Lock()
        count = 0

        def execute(req):
            nonlocal count
            if req.priority == 3:
                with lock:
                    count += 1
                    if count == 3:
                        running.set()
                if not entered.wait(5):
                    raise RuntimeError("foreground launch timed out")
            else:
                entered.set()
            return req.key

        def request(key, priority):
            return Request(key, priority, ResourceProfile(
                10, 5*GIB, priority == 3))

        px = [request(f"opaque-{i}", 3) for i in range(4)]
        core = request("core-test", 1)
        with Dispatcher(budget, execute) as d:
            self.assertEqual(d.dispatch(px), px[:3])
            self.assertTrue(running.wait(2))
            self.assertEqual(d.dispatch([core, *px]), [core])
            self.assertTrue(entered.wait(2))
            results = []
            while d.inflight:
                results.extend(d.collect(timeout=2))
            self.assertEqual({r.key for r, status, value in results},
                             {core.key, *(r.key for r in px[:3])})
            self.assertTrue(all(status == "finished" for _, status, _ in results))

    def test_deferral_is_not_scientific_failure(self):
        budget = Budget(30, 30*GIB, 5*GIB, 2, 10, 5*GIB)
        req = Request("opaque", 3, ResourceProfile(10, 5*GIB, True))

        def execute(_):
            raise Deferred("capacity")

        with Dispatcher(budget, execute) as d:
            self.assertEqual(d.dispatch([req, req]), [req])
            self.assertEqual(d.collect(timeout=2),
                             [(req, "deferred", "capacity")])
            self.assertEqual(d.dispatch([req]), [req])
