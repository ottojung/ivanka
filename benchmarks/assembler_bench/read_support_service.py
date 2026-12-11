"""One bounded backfill worker for all three independent v2 support families.

The durable scheduler is not evidence. Every measurement is produced by the
existing source-bound double-readback worker and retained in its own cache.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import signal
import tempfile
import time

from . import branch_data, diagnostic_pool
from . import continuity_support as continuity
from . import continuity_support_worker as continuity_worker
from . import exact_likelihood as exact
from . import exact_likelihood_service as scheduler
from . import kmer_support as kmer
from . import kmer_support_worker as kmer_worker
from . import paired_consistency as paired
from . import paired_consistency_worker as paired_worker
from . import read_metrics_cache as cache
from . import read_metrics_core as core

FAMILIES = {
    "kmer": (kmer, kmer_worker),
    "continuity": (continuity, continuity_worker),
    "paired": (paired, paired_worker),
}


def token_for(name, revision="v2"):
    module, _ = FAMILIES[name]
    if name == "paired":
        # The revision must match the cache: a version 3 job is addressed by
        # its version 3 policy binding, never by the retained version 2 one.
        module.require_revision(revision)
        return lambda job, stage: module.digest(
            module.revision_binding(revision, job["base"], stage))
    return lambda job, stage: module.digest(module.stage_binding(job["base"], stage))


def signed_groups(stores, *, cohort=None, aliases=(), tools=()):
    with tempfile.TemporaryDirectory(prefix="read-support-snapshot-") as tmp:
        branch = branch_data.Branch(tmp)
        tip = branch.tip()
        exact.require(tip is not None, "signed benchmark-data unavailable")
        report = branch_data.unpack_report(branch.read(tip))
        for module, _ in FAMILIES.values():
            module.validate_report(report)
        return tip, {
            name: worker.jobs(report, stores[name], cohort=cohort,
                              aliases=aliases, tools=tools)
            for name, (_, worker) in FAMILIES.items()
        }


def refresh_groups(stores, previous, *, cohort=None, aliases=(), tools=()):
    """Refresh signed groups, retaining the prior mapping across version skew.

    A newer transport generation is retryable version skew: the publisher
    may be ahead of this checkout. Corruption and identity errors still
    propagate, and a skewed frame is never treated as progress.
    """
    try:
        tip, groups = signed_groups(stores, cohort=cohort, aliases=aliases, tools=tools)
    except branch_data.UnsupportedSnapshot as error:
        print("READ_SUPPORT_BACKFILL_SNAPSHOT_UNSUPPORTED", str(error), flush=True)
        return None, previous, error
    return tip, groups, None


def choose(groups, stores, states, cursor, now, *, paired_revision="v2"):
    names = tuple(FAMILIES)
    for offset in range(len(names)):
        index = (cursor + offset) % len(names)
        name = names[index]
        batch = scheduler.choose(groups.get(name, []), stores[name], states[name], now, 1,
                                 token_for=token_for(name, paired_revision))
        if batch:
            return name, batch[0], (index + 1) % len(names)
    return None


def initialize(options, px_root, sibling, pin, versions, root, paired_revision="v2"):
    for name, (_, worker) in FAMILIES.items():
        if name == "paired":
            worker.initialize(options, px_root, sibling, pin, versions, root / name,
                              paired_revision)
        else:
            worker.initialize(options, px_root, sibling, pin, versions, root / name)


def process(name, group):
    return FAMILIES[name][1].process(group)


def run(options, px_root, sibling, pin, versions, root, *, limit=None,
        cohort=None, aliases=(), tools=(), once=False, paired_revision="v2",
        stopping=lambda: False):
    exact.require(limit is None or type(limit) is int and limit >= 1,
                  "invalid support service group limit")
    paired.require_revision(paired_revision)
    root = Path(root).absolute()
    for p in (*options.values(), px_root, sibling, versions):
        if isinstance(p, Path) and p.is_dir():
            exact.require(not root.resolve().is_relative_to(p.resolve())
                          and not p.resolve().is_relative_to(root.resolve()),
                          "support cache overlaps source root")
    # Do not adopt an existing likelihood or unrelated cache as a support root.
    root = cache.private_directory(root)
    exact.require(all(p.name in {*FAMILIES, "scheduler"} for p in root.iterdir()),
                  "unexpected support cache layout")
    with exact.controller_lock(root) as controller:
        stores = {}
        states = {}
        for name, (module, _) in FAMILIES.items():
            if name == "paired":
                module.revision_verify(paired_revision)
                stores[name] = module.Cache(root / name,
                                            revision=paired_revision)
            else:
                module.verify_implementation()
                stores[name] = module.Cache(root / name)
            states[name] = scheduler.Scheduler(root / name / "scheduler")
        rotation = scheduler.Scheduler(root / "scheduler")
        completed = 0
        refresh_at = 0.
        idle = False
        groups = {}
        with ProcessPoolExecutor(max_workers=1, **diagnostic_pool.kwargs(
                controller, initialize,
                (options, px_root, sibling, pin, versions, root,
                 paired_revision))) as pool:
            while not stopping():
                if time.monotonic() >= refresh_at:
                    tip, groups, skew = refresh_groups(
                        stores, groups, cohort=cohort, aliases=aliases, tools=tools)
                    refresh_at = time.monotonic() + scheduler.REFRESH_SECONDS
                    if skew is None:
                        print("READ_SUPPORT_BACKFILL_SNAPSHOT", tip,
                              json.dumps({n: len(g) for n, g in groups.items()}, sort_keys=True),
                              flush=True)
                    idle = False
                now = time.time()
                docs = {n: state.read(now) for n, state in states.items()}
                turn = rotation.read(now)
                exact.require(not turn["cooldown"] and turn["cursor"] < len(FAMILIES),
                              "invalid support family rotation")
                selected = choose(groups, stores, docs, turn["cursor"], now,
                                  paired_revision=paired_revision)
                if not selected:
                    if not idle:
                        print("READ_SUPPORT_BACKFILL_IDLE", flush=True)
                        idle = True
                    if once:
                        return
                    time.sleep(min(10, max(0., refresh_at - time.monotonic())))
                    continue
                if stopping():
                    return
                idle = False
                name, group, next_cursor = selected
                for row in pool.submit(process, name, group).result():
                    print(json.dumps({"family": name, **row}, sort_keys=True, allow_nan=False),
                          flush=True)
                scheduler.record_completion(group, stores[name], docs[name], time.time(),
                                            token_for=token_for(name, paired_revision))
                states[name].write(docs[name])
                turn["cursor"] = next_cursor
                rotation.write(turn)
                completed += 1
                if limit is not None and completed >= limit:
                    return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--px-root", type=Path, required=True)
    parser.add_argument("--sibling-registry", type=Path)
    parser.add_argument("--sibling-sha256")
    parser.add_argument("--registry-versions", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--cohort", choices=("real", "synthetic"))
    parser.add_argument("--alias", action="append", default=[])
    parser.add_argument("--tool", action="append", default=[])
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--paired-revision", choices=paired.REVISIONS,
                        default="v2")
    a = vars(parser.parse_args())
    keys = ("px_root", "sibling_registry", "sibling_sha256", "registry_versions", "cache",
            "limit", "cohort", "alias", "tool", "once", "paired_revision")
    root, sibling, pin, versions, dest, limit, cohort, aliases, tools, once, revision = (
        a.pop(k) for k in keys)
    stopping = False

    def stop(_sig, _frame):
        nonlocal stopping
        stopping = True

    old = signal.signal(signal.SIGTERM, stop)
    try:
        run(a, root, sibling, pin, versions, dest, limit=limit, cohort=cohort,
            aliases=aliases, tools=tools, once=once, paired_revision=revision,
            stopping=lambda: stopping)
    finally:
        signal.signal(signal.SIGTERM, old)


if __name__ == "__main__":
    main()
