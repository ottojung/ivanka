"""Hermetic same-priority fairness of the in-process dispatch engine.

The durable pool decides how many arms may run, and core priority is strict
foreground precedence. This suite covers the remaining ordering question:
when several requests of the *same* priority stay pending across calls, the
engine must rotate service instead of always taking the input-order head.

Before least-served rotation, six rounds of a two-key same-priority queue
served the first key six times and the second key zero times. The rotation is
opaque-key based, never assembler based, and it must not relax priority
preemption or introduce a filesystem capacity query.
"""
import os
import unittest
from unittest.mock import patch

from assembler_bench.parallel_dispatch import Dispatcher, FairOrder
from benchmarks.kernel_accounting.profile import ResourceProfile
from fail_closed_guard.resource_budget import Budget, GIB, Request


def request(key, priority=1):
    return Request(key, priority, ResourceProfile(10, 5 * GIB, priority == 3))


def budget(core_slots=1):
    return Budget(30, 30 * GIB, 5 * GIB, core_slots, 10, 5 * GIB)


class FairOrderUnitTests(unittest.TestCase):
    def test_order_is_deterministic_and_does_not_mutate_input(self):
        ledger = FairOrder()
        pending = [request("arm-c"), request("arm-a"), request("arm-b")]
        first = [r.key for r in ledger.order(pending)]
        second = [r.key for r in ledger.order(pending)]
        self.assertEqual(first, ["arm-c", "arm-a", "arm-b"])
        self.assertEqual(first, second)
        self.assertEqual([r.key for r in pending],
                         ["arm-c", "arm-a", "arm-b"])

    def test_service_count_rotates_equal_priority_keys(self):
        ledger = FairOrder()
        a, b = request("arm-a"), request("arm-b")
        self.assertEqual([r.key for r in ledger.order([a, b])],
                         ["arm-a", "arm-b"])
        ledger.record([a])
        self.assertEqual([r.key for r in ledger.order([a, b])],
                         ["arm-b", "arm-a"])
        ledger.record([b])
        self.assertEqual([r.key for r in ledger.order([a, b])],
                         ["arm-a", "arm-b"])

    def test_opaque_key_names_never_break_ties(self):
        ledger = FairOrder()
        z, a = request("z-arm"), request("a-arm")
        self.assertEqual([r.key for r in ledger.order([z, a])],
                         ["z-arm", "a-arm"])
        ledger.served = {"z-arm": 1}
        self.assertEqual([r.key for r in ledger.order([z, a])],
                         ["a-arm", "z-arm"])

    def test_completed_keys_are_forgotten(self):
        ledger = FairOrder()
        a, b = request("arm-a"), request("arm-b")
        ledger.record([a, a, a])
        ledger.order([b])
        self.assertEqual(ledger.served, {})


class DispatcherFairnessTests(unittest.TestCase):
    def run_rounds(self, keys, rounds):
        requests = {key: request(key) for key in keys}
        served = {key: 0 for key in keys}
        with Dispatcher(budget(), lambda r: r.key) as dispatch:
            for _ in range(rounds):
                for chosen in dispatch.dispatch(list(requests.values())):
                    served[chosen.key] += 1
                while dispatch.inflight:
                    dispatch.collect(timeout=2)
        return served

    def test_requeued_same_priority_arm_does_not_starve_peer(self):
        served = self.run_rounds(["arm-a", "arm-b"], 6)
        self.assertEqual(served, {"arm-a": 3, "arm-b": 3})

    def test_cross_workstream_keys_receive_equal_service(self):
        keys = ["workstream-one/arm-1", "workstream-one/arm-2",
                "workstream-two/arm-1", "workstream-two/arm-2"]
        served = self.run_rounds(keys, 8)
        self.assertEqual(set(served.values()), {2})
        self.assertEqual(sum(served[key] for key in keys[:2]),
                         sum(served[key] for key in keys[2:]))

    def test_strict_priority_is_never_relaxed_by_fairness(self):
        p0, p1, p2 = request("core-p0", 0), request("core-p1", 1), request("core-p2", 2)
        px = request("background", 3)
        with Dispatcher(budget(core_slots=1),
                        lambda r: r.key) as dispatch:
            dispatch.fairness.record([p0] * 50)
            chosen = dispatch.dispatch([p2, px, p1, p0])
            self.assertEqual(chosen[0], p0)
            self.assertNotIn(p1, chosen)
            self.assertNotIn(p2, chosen)
            while dispatch.inflight:
                dispatch.collect(timeout=2)
            # Background work never delays a waiting core request.
            self.assertEqual(dispatch.dispatch([px, p1])[0], p1)

    def test_no_filesystem_capacity_query_in_dispatch(self):
        with patch.object(os, "statvfs",
                          side_effect=AssertionError("free-space query")):
            self.assertEqual(self.run_rounds(["arm-a", "arm-b"], 2),
                             {"arm-a": 1, "arm-b": 1})


if __name__ == "__main__":
    unittest.main()
