"""Run the canonical Python suite, in parallel worker processes by default.

Every test from the ordinary ``unittest`` discovery still runs in this one
canonical suite; nothing is filtered, skipped or moved to another job.  The
workers exist only to overlap the suite's I/O waits (durability fsyncs and
subprocess handshakes), which dominate its wall time.

The parent discovers the suite once, then forks workers that inherit the
imported modules and the discovered test objects and claim work through a
shared cursor.  Each worker writes one JSON line per task; the parent
aggregates them and reproduces ``unittest``'s failure report and exit
status.  Platforms without ``fork`` fall back to the ordinary serial run.

``read_metrics_oracle.emission`` is a pure function of its three string
arguments, so the suite also memoizes it exactly.  The memo lives only in
this test process: production code and the pinned scientific
implementation identity are untouched.
"""
import fcntl
import io
import json
import os
import sys
import tempfile
import unittest
from functools import lru_cache

from benchmarks import read_metrics_oracle


def install_emission_memo():
    """Memoize the pure oracle emission for this process, once."""
    if getattr(read_metrics_oracle.emission, "cache_info", None) is not None:
        return read_metrics_oracle.emission
    read_metrics_oracle.emission = lru_cache(maxsize=None)(read_metrics_oracle.emission)
    return read_metrics_oracle.emission


def _groups():
    """Discover the canonical suite and group its tests by defining module.

    Keeping a whole module in one task preserves its original order and its
    module/class fixture semantics exactly as in the serial suite.
    """
    suite = unittest.TestLoader().discover("benchmarks", pattern="test_*.py")
    grouped = {}
    order = []
    stack = [suite]
    while stack:
        item = stack.pop()
        if isinstance(item, unittest.TestSuite):
            stack.extend(reversed(item._tests))
            continue
        module = item.__class__.__module__
        if module not in grouped:
            grouped[module] = []
            order.append(module)
        grouped[module].append(item)
    return [(module, grouped[module]) for module in order]


def _claim(cursor_fd, lock_fd, total):
    """Atomically claim the next task index, or return None when exhausted."""
    fcntl.flock(lock_fd, fcntl.LOCK_EX)
    try:
        os.lseek(cursor_fd, 0, os.SEEK_SET)
        index = int(os.read(cursor_fd, 32) or b"0")
        if index >= total:
            return None
        os.lseek(cursor_fd, 0, os.SEEK_SET)
        os.ftruncate(cursor_fd, 0)
        os.write(cursor_fd, str(index + 1).encode())
        return index
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)


def _emit(result_fd, record):
    """Append one record atomically; concurrent workers share the file."""
    os.write(result_fd, (json.dumps(record) + "\n").encode())


def _worker(cursor_fd, lock_fd, result_fd, groups):
    """Claim tasks from the shared cursor and record their results."""
    while True:
        index = _claim(cursor_fd, lock_fd, len(groups))
        if index is None:
            break
        module, tests = groups[index]
        _emit(result_fd, {"event": "start", "index": index, "module": module})
        stream = io.StringIO()
        result = unittest.TextTestRunner(stream=stream, verbosity=0).run(
            unittest.TestSuite(tests))
        _emit(result_fd, {
            "event": "done",
            "index": index,
            "module": module,
            "tests": result.testsRun,
            "failures": [[t.id(), tb] for t, tb in result.failures],
            "errors": [[t.id(), tb] for t, tb in result.errors],
            "skipped": [t.id() for t, _ in result.skipped],
        })


def _worker_count():
    raw = os.environ.get("IVANKA_SUITE_WORKERS")
    if raw:
        return max(1, int(raw))
    return max(1, min(8, os.cpu_count() or 1))


def _run_parallel(groups, workers):
    expected = sum(len(tests) for _, tests in groups)
    scratch = tempfile.mkdtemp(prefix="ivanka-suite-")
    result_path = os.path.join(scratch, "results.jsonl")
    cursor_path = os.path.join(scratch, "cursor")
    lock_path = os.path.join(scratch, "cursor.lock")
    with open(cursor_path, "wb") as cursor:
        cursor.write(b"0")
    open(lock_path, "wb").close()
    pids = []
    for _ in range(workers):
        result_fd = os.open(result_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        cursor_fd = os.open(cursor_path, os.O_RDWR)
        lock_fd = os.open(lock_path, os.O_RDWR)
        pid = os.fork()
        if pid == 0:  # child
            try:
                _worker(cursor_fd, lock_fd, result_fd, groups)
            except BaseException:
                import traceback
                traceback.print_exc()
                sys.stdout.flush()
                os._exit(1)
            sys.stdout.flush()
            os._exit(0)
        os.close(result_fd)
        os.close(cursor_fd)
        os.close(lock_fd)
        pids.append(pid)
    statuses = [os.waitpid(pid, 0)[1] for pid in pids]
    summary = {"tests": 0, "failures": [], "errors": [], "skipped": [],
               "started": {}, "done": set()}
    with open(result_path) as lines:
        for line in lines:
            record = json.loads(line)
            if record["event"] == "start":
                summary["started"][record["index"]] = record["module"]
            else:
                summary["done"].add(record["index"])
                summary["tests"] += record["tests"]
                summary["failures"].extend(record["failures"])
                summary["errors"].extend(record["errors"])
                summary["skipped"].extend(record["skipped"])
    for index, module in summary["started"].items():
        if index not in summary["done"]:
            summary["errors"].append(
                [module, f"worker process died while running {module}\n"])
    for tid, traceback in sorted(summary["failures"]):
        print(f"\nFAIL: {tid}\n{traceback}")
    for tid, traceback in sorted(summary["errors"]):
        print(f"\nERROR: {tid}\n{traceback}")
    bad = len(summary["failures"]) + len(summary["errors"])
    skipped = len(summary["skipped"])
    print(f"\nRan {summary['tests']} tests in {workers} parallel workers")
    if summary["tests"] != expected:
        print(f"ERROR: discovered {expected} tests but ran {summary['tests']}")
        bad += 1
    print(f"FAILED ({bad} failures/errors, {skipped} skipped)" if bad else
          (f"OK ({skipped} skipped)" if skipped else "OK"))
    if any(status != 0 for status in statuses) and not bad:
        print(f"worker exit statuses: {statuses}")
        return 1
    return 0 if bad == 0 else 1


def _run_serial():
    suite = unittest.TestLoader().discover("benchmarks", pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


def main():
    install_emission_memo()
    workers = _worker_count()
    if workers == 1 or not hasattr(os, "fork"):
        return _run_serial()
    return _run_parallel(_groups(), workers)


if __name__ == "__main__":
    sys.exit(main())
