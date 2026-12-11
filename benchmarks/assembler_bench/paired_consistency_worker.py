"""Read-only bounded paired backfill from a signed public snapshot.

Independent calculations share a deterministic original-pair sample within
each case, not between candidates.  No existing benchmark output is changed.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path

from benchmarks import read_metrics_paired_consistency as evaluator
from benchmarks import read_metrics_paired_consistency_v3 as evaluator_v3
from benchmarks import read_metrics_oracle as oracle
from benchmarks import read_metrics_paired_index as indexed
from benchmarks import read_metrics_paired_index_v3 as indexed_v3
from . import branch_data
from . import paired_consistency as paired
from . import read_metrics_archive_publication as archive_pub
from . import read_metrics_core as core
from . import read_metrics_publication as px_pub
from .exact_likelihood_worker import Sources

CFG = oracle.Config()


def calculation_modules(revision):
    """Scalar evaluator and exact index of one explicit revision.

    The indexed consumer must be the index of the same revision as the
    scalar evaluator; the proof is built by the same revision's proof family,
    so a version 3 calculation never records a version 2 implementation.
    """
    paired.require_revision(revision)
    if revision == "v3":
        return evaluator_v3, indexed_v3
    return evaluator, indexed


def jobs(report, store, *, cohort=None, aliases=(), tools=()):
    """Only authenticated prior stage proofs; never schedule a failed arm."""
    groups = defaultdict(list)
    seen = set()
    for run in report["runs"]:
        if run["cohort"] not in ("real", "synthetic") or (cohort and run["cohort"] != cohort):
            continue
        for row in run["samples"]:
            alias = row["alias"]
            if aliases and alias not in aliases:
                continue
            for tool in run["tools"]:
                if tools and tool not in tools:
                    continue
                base = paired.base_proof(row, tool)
                if base is None:
                    continue
                paired.row_identity(run, row, tool, base)
                kind = "archive" if tool in row.get(archive_pub.KEY, {}) else "px"
                if kind == "archive":
                    archive_pub.validate_row(run, row, tool, base)
                else:
                    s = base["source"]
                    case = {"cohort": s["cohort"], "canonical_alias": s["alias"],
                            "image_sha256": s["image_sha256"], "input_sha256": s["reads"],
                            "output_sha256": s["covered_sha256"], "outcome": "success",
                            "diagnostics": px_pub.proof_values(base), px_pub.KEY: base}
                    px_pub.validate(case, tool)
                pending = [stage for stage in paired.STAGES
                           if base["stages"][stage]["status"] == "measured"
                           and store.get(base, stage) is None]
                if pending:
                    key = (run["cohort"], alias, tool)
                    paired.require(key not in seen,
                                       "duplicate signed paired arm")
                    seen.add(key)
                    groups[key[:2]].append({"kind": kind, "base": base,
                                            "stages": pending})
    return [groups[k] for k in sorted(
        groups, key=lambda k: hashlib.sha256(":".join(k).encode()).digest())]


def measure_once(source_reader, group, revision="v2"):
    """One complete reread, with bounded reuse for byte-identical stage inputs."""
    calc, fast_index = calculation_modules(revision)
    paired.revision_verify(revision)
    bound = [source_reader.bind(job) for job in group]
    first = group[0]["base"]
    paths = bound[0][0]
    pins = {m: core.sha(path) for m, path in zip(("R1", "R2"), paths, strict=True)}
    paired.require(all(b[0] == paths and j["base"]["source"]["reads"] == pins
                           and j["base"]["sampling"] == first["sampling"]
                           and (j["base"]["source"]["cohort"], j["base"]["source"]["alias"])
                           == (first["source"]["cohort"], first["source"]["alias"])
                           for j, b in zip(group, bound, strict=True)),
                       "paired group does not share original sample")
    pairs, total = oracle.original_pair_sample(*paths, CFG.max_pairs)
    paired.require(first["sampling"] == {"method": "bottom-k",
                                             "sampled_pairs": len(pairs),
                                             "original_pair_count": total},
                       "original sample differs")
    memo = {}
    proofs = []
    for job, (_, stages) in zip(group, bound, strict=True):
        result = {}
        for stage, seqs in stages.items():
            # Preserve exact input strings and multiplicity; the evaluator
            # canonicalizes reverse complements and collapses exact duplicates.
            key = tuple(sorted(seqs))
            if key not in memo:
                try:
                    memo[key] = (calc.evaluate(key, pairs, CFG), False)
                except ValueError as exc:
                    if str(exc) != "paired consistency occurrence budget exceeded":
                        raise
                    try:
                        memo[key] = (fast_index.evaluate(key, pairs, CFG), True)
                    except fast_index.BudgetExceeded as limit:
                        # A missing stage stays missing, never a zero or a
                        # partially calculated value. Sibling stages may finish.
                        memo[key] = (str(limit), None)
            calculation, used_index = memo[key]
            if used_index is None:
                result[stage] = {"unavailable": calculation}
            else:
                result[stage] = paired.revision_make_proof(
                    revision, job["base"], stage, calculation,
                    indexed_calculation=used_index)
        proofs.append(result)
    paired.require(pins == {m: core.sha(path)
                                for m, path in zip(("R1", "R2"), paths, strict=True)}
                       and all(source_reader.bind(job) == b
                               for job, b in zip(group, bound, strict=True)),
                       "paired sources changed during measurement")
    paired.revision_verify(revision)
    return proofs


def measure_group(source_reader, store, group):
    revision = store.revision
    first = measure_once(source_reader, group, revision)
    second = measure_once(source_reader, group, revision)
    paired.require(first == second,
                       "independent paired recomputation differs")
    for job, proofs in zip(group, second, strict=True):
        for stage, proof in proofs.items():
            if "unavailable" not in proof:
                store.put(job["base"], stage, proof)
    return second


STATE = None


def initialize(options, px_root, sibling_path, sibling_pin, versions_dir, cache_root,
               revision="v2"):
    global STATE
    STATE = (Sources(options, px_root, sibling_path, sibling_pin, versions_dir),
             paired.Cache(cache_root, revision=revision))


def outcome(job, proof):
    refused = {stage: row["unavailable"] for stage, row in proof.items()
               if "unavailable" in row}
    measured = {stage: row for stage, row in proof.items() if stage not in refused}
    return {"source": job["base"]["source"],
            "status": "partial" if refused and measured else
                      "budget_exceeded" if refused else "verified",
            "stages": measured, **({"refused_stages": refused} if refused else {})}


def process(group):
    sources, store = STATE
    result = []
    # One unavailable historical arm does not discard good same-case arms.
    usable = []
    for job in group:
        try:
            sources.bind(job)
            usable.append(job)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            result.append({"source": job["base"]["source"], "status": "unavailable",
                           "reason": type(exc).__name__})
    if not usable:
        return result
    try:
        proofs = measure_group(sources, store, usable)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        proofs = []
        for job in usable:
            try:
                proof = measure_group(sources, store, [job])[0]
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                result.append({"source": job["base"]["source"], "status": "unavailable",
                               "reason": type(exc).__name__})
            else:
                result.append(outcome(job, proof))
        return result
    return result + [outcome(j, p) for j, p in zip(usable, proofs, strict=True)]


def select_groups(groups, *, limit, shard_count=1, shard_index=0):
    """Use stable case shards to prevent blocked cases starving other shards."""
    paired.require(type(limit) is int and limit >= 1
                       and type(shard_count) is int and shard_count >= 1
                       and type(shard_index) is int and 0 <= shard_index < shard_count,
                       "invalid paired backfill shard")
    selected = []
    for group in groups:
        source = group[0]["base"]["source"]
        key = (source["cohort"] + ":" + source["alias"]).encode()
        if int.from_bytes(hashlib.sha256(key).digest(), "big") % shard_count == shard_index:
            selected.append(group)
            if len(selected) == limit:
                break
    return selected


def run(options, px_root, sibling_path, sibling_pin, versions_dir, cache_root, report,
        *, workers=1, limit=1, cohort=None, aliases=(), tools=(),
        shard_count=1, shard_index=0, revision="v2"):
    paired.require(type(workers) is int and 1 <= workers <= 2
                       and type(limit) is int and limit >= 1,
                       "bounded paired backfill required")
    store = paired.Cache(cache_root, revision=revision)
    for p in (*options.values(), px_root):
        if isinstance(p, Path) and p.is_dir():
            paired.require(not store.root.is_relative_to(p.resolve()),
                               "cache inside source root")
    groups = select_groups(jobs(report, store, cohort=cohort, aliases=aliases, tools=tools),
                           limit=limit, shard_count=shard_count, shard_index=shard_index)
    print("PAIRED_SUPPORT_GROUPS", len(groups), flush=True)
    with ProcessPoolExecutor(max_workers=workers, initializer=initialize,
                             initargs=(options, px_root, sibling_path, sibling_pin,
                                       versions_dir, store.root, store.revision)) as pool:
        futures = [pool.submit(process, g) for g in groups]
        for future in as_completed(futures):
            for row in future.result():
                print(json.dumps(row, sort_keys=True, allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--px-root", type=Path, required=True)
    parser.add_argument("--sibling-registry", type=Path)
    parser.add_argument("--sibling-sha256")
    parser.add_argument("--registry-versions", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--snapshot-repository", type=Path, required=True)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--cohort", choices=("real", "synthetic"))
    parser.add_argument("--alias", action="append", default=[])
    parser.add_argument("--tool", action="append", default=[])
    parser.add_argument("--revision", choices=paired.REVISIONS, default="v2")
    a = vars(parser.parse_args())
    names = ("px_root", "sibling_registry", "sibling_sha256", "registry_versions",
             "cache", "snapshot_repository", "snapshot", "workers", "limit",
             "cohort", "alias", "tool", "shard_count", "shard_index", "revision")
    (root, sibling, pin, versions, cache, repo, commit, workers, limit, cohort,
     aliases, tools, shard_count, shard_index, revision) = (a.pop(k) for k in names)
    frame = branch_data.read_local_commit(repo, commit)
    report = json.loads(branch_data.unpack(frame)["runs.json"])
    run(a, root, sibling, pin, versions, cache, report, workers=workers, limit=limit,
        cohort=cohort, aliases=aliases, tools=tools,
        shard_count=shard_count, shard_index=shard_index, revision=revision)


if __name__ == "__main__":
    main()
