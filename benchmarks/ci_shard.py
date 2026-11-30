"""Deterministic sharding of the exact unittest discovery suite.

Loads the same suite as:
    python -m unittest discover -s benchmarks -p 'test_*.py' -v

using TestLoader.discover with the original discovery root and sys.path, so
load_tests, skips, import errors and inherited duplicate test IDs are
preserved. The suite is flattened and partitioned by whole test modules (the
module prefix of test.id()), except for explicitly weighed heavy classes that
are kept intact but placed independently. Before any test runs, the full
discovered Counter(test.id()) is compared with the aggregate of all shards; a
new discrepancy, an empty shard, or a discovery error fails closed.
"""

from __future__ import annotations

import argparse
import collections
import unittest


START_DIR = "benchmarks"
PATTERN = "test_*.py"

# Measured wall-clock seconds for the independently runnable heavy groups.
# These are placement weights only; they never gate, skip or alter a test.
HEAVY_GROUP_SECONDS = {
    "test_px_cohort_ingest.PxCohortIngestTests": 845,
    "test_assembler_bench_publication": 538,
    "test_px_cohort_ingest.PxCohortSyntheticIngestTests": 414,
    "test_px_ram_semantics": 341,
    "test_assembler_bench_neutral_multi": 106,
    "test_container_image_identity": 104,
    "test_assembler_bench_live_progress": 80,
    "test_assembler_bench_dedicated_publication": 78,
    "test_remap_publisher_image_pin": 71,
    "test_assembler_bench_hxb2_preview": 59,
    "test_assembler_bench_current_dedicated_views": 43,
    "test_compressed_tables": 39,
}

# Cohort ingest holds heavy classes with separate fixtures, so this module is
# grouped at class granularity: the classes can be placed independently while
# every class, and its fixture setup, stays intact on exactly one shard.
CLASS_SPLIT_MODULES = frozenset({"test_px_cohort_ingest"})


def flatten(suite):
    """Yield test instances in the suite's original order."""
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def discover_tests():
    """Discover with the original root/pattern and return a flat test list."""
    loader = unittest.TestLoader()
    suite = loader.discover(START_DIR, pattern=PATTERN)
    if loader.errors:
        raise RuntimeError("test discovery errors: " + "; ".join(loader.errors))
    tests = list(flatten(suite))
    broken = [t.id() for t in tests if type(t).__name__ == "_FailedTest"]
    if broken:
        raise RuntimeError("discovery produced failed imports: " + ", ".join(broken))
    return tests


def module_group(test):
    """Module prefix of a test id, e.g. ``memory_guard.test_guard``."""
    module = type(test).__module__
    if test.id().startswith(module + "."):
        return module
    # Unusual dynamic test ids: strip the class and method components.
    return ".".join(test.id().split(".")[:-2])


def group_key(test):
    """Placement group for a test: a whole module, or one class of a split module."""
    module = module_group(test)
    if module in CLASS_SPLIT_MODULES:
        return f"{module}.{type(test).__name__}"
    return module


def weighted_assignment(total):
    """Place known heavy groups longest-first on the least-loaded shard."""
    if total < 1:
        raise ValueError("total must be >= 1")
    loads = [0] * total
    assignment = {}
    for key, seconds in sorted(
        HEAVY_GROUP_SECONDS.items(), key=lambda item: (-item[1], item[0])
    ):
        index = min(range(total), key=lambda i: (loads[i], i))
        assignment[key] = index
        loads[index] += seconds
    return assignment


def partition(tests, total):
    """Assign module groups round-robin, balancing the known heavy groups."""
    if total < 1:
        raise ValueError("total must be >= 1")
    # Whole-module round-robin remains the default, so unweighed modules keep
    # their existing shard and their discovered order.
    groups = sorted({module_group(t) for t in tests})
    default = {group: index % total for index, group in enumerate(groups)}
    heavy = weighted_assignment(total)
    shards = [[] for _ in range(total)]
    for test in tests:
        index = heavy.get(group_key(test), default[module_group(test)])
        shards[index].append(test)
    return shards


def verify(tests, shards):
    """Fail on any new difference from unsharded discovery or an empty shard."""
    original = collections.Counter(t.id() for t in tests)
    aggregate = collections.Counter(t.id() for shard in shards for t in shard)
    if aggregate != original:
        raise RuntimeError(
            "shard aggregate differs from discovery: "
            f"missing={dict(original - aggregate)} extra={dict(aggregate - original)}"
        )
    if sum(len(shard) for shard in shards) != len(tests):
        raise RuntimeError("shard instance count differs from discovery")
    if any(not shard for shard in shards):
        raise RuntimeError("empty shard")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--total", type=int, default=4)
    parser.add_argument("--index", type=int)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    tests = discover_tests()
    shards = partition(tests, args.total)
    verify(tests, shards)

    if args.self_test:
        print(
            f"discovery OK: {len(tests)} test instances, "
            f"{len(set(t.id() for t in tests))} unique ids, "
            f"{len(shards)} non-empty shards"
        )
        return 0

    if args.index is None or not 0 <= args.index < args.total:
        raise SystemExit(f"--index must be in [0, {args.total})")
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.TestSuite(shards[args.index])
    )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
