"""Hermetic balancer-neutrality regressions: assembler-opaque admission.

The global preemptible balancer admits exact benchmark requests, never
assembler names. This locks three acceptance invariants that are otherwise
easy to regress with a well-meaning special case:

- no per-assembler scheduling branch (remap/Unicycler/SAVAGE or any other
  tool-specific tie) in the admission path;
- no filesystem free-space admission query in the admission path;
- no pause/freeze/suspend primitive in the admission path (CPU-idle
  priority is the noninterrupting mechanism; suspension stays disabled
  until both timeout layers account for it).

The admission path is exactly these four sources: the capacity policy,
the durable claim transaction, the in-process dispatch engine, and the
kernel-enforced resource profile. Documentation may state the
prohibition; code must not implement the prohibited branch.
"""
import re
import unittest
from pathlib import Path

from fail_closed_guard.resource_budget import Budget, Request, GIB
from benchmarks.kernel_accounting.profile import ResourceProfile

SOURCES = (
    Path(__file__).resolve().parent / "fail_closed_guard" / "resource_budget.py",
    Path(__file__).resolve().parent / "fail_closed_guard" / "resource_pool.py",
    Path(__file__).resolve().parent / "assembler_bench" / "parallel_dispatch.py",
    Path(__file__).resolve().parent / "kernel_accounting" / "profile.py",
)

# Distinctive tool identities. Generic words such as "assembler" are the
# neutrality statement itself and are allowed; these names are not.
ASSEMBLER_TOKENS = (
    "savage",
    "unicycler",
    "remap",
    "spades",
    "megahit",
    "abyss",
    "velvet",
    "haploflow",
    "idba",
    "penguin",
    "g2p",
)

# Code-level filesystem capacity queries. Doc phrases such as "No
# available-space threshold" state the prohibition and contain none of
# these tokens.
FREESPACE_TOKENS = (
    "disk_usage",
    "statvfs",
    "disk_free",
    "free_space",
    "f_bavail",
    "f_bfree",
    "shutil.disk",
    "get_free",
)

# Suspension primitives. Doc phrases such as "do not pause" live in docs,
# not in these four sources; code here must not suspend.
SUSPEND_PATTERNS = (
    r"\bpause\b",
    r"freeze",
    r"\bthaw\b",
    r"SIGSTOP",
    r"SIGTSTP",
)


def _text(path):
    return Path(path).read_text()


class BalancerNeutralityTests(unittest.TestCase):
    def test_admission_sources_exist(self):
        for path in SOURCES:
            self.assertTrue(path.is_file(), "missing balancer source: " + str(path))

    def test_no_assembler_specific_branch(self):
        for path in SOURCES:
            text = _text(path).lower()
            for token in ASSEMBLER_TOKENS:
                self.assertNotIn(token, text,
                                 f"assembler-specific tie {token!r} in {path.name}")

    def test_no_freespace_admission_query(self):
        for path in SOURCES:
            text = _text(path).lower()
            for token in FREESPACE_TOKENS:
                self.assertNotIn(token, text,
                                 f"free-space admission query {token!r} in {path.name}")

    def test_no_pause_freeze_suspend(self):
        for path in SOURCES:
            text = _text(path)
            for pattern in SUSPEND_PATTERNS:
                self.assertIsNone(re.search(pattern, text),
                                  f"suspension primitive {pattern!r} in {path.name}")

    def test_uniform_profile_rejects_historical_threads(self):
        budget = Budget(30, 30 * GIB, 5 * GIB, 2, 10, 5 * GIB)
        live = Request("opaque-live", 1,
                       ResourceProfile(10, 5 * GIB, False))
        budget.validate(live)
        stale = Request("opaque-stale", 1,
                        ResourceProfile(2, 5 * GIB, False))
        with self.assertRaises(ValueError):
            budget.validate(stale)

    def test_core_priority_is_strict_p0_over_p1_over_p2(self):
        budget = Budget(30, 30 * GIB, 5 * GIB, 1, 10, 5 * GIB)

        def req(key, priority):
            return Request(key, priority,
                           ResourceProfile(10, 5 * GIB, priority == 3))

        pending = [req("core-p2", 2), req("core-p1", 1), req("core-p0", 0)]
        self.assertEqual([r.key for r in budget.decide([], pending)],
                         ["core-p0"])
