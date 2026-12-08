"""Propose common paired-read remapping diagnostics for original rival outputs.

Not the MiCall scratch SAM. No assembly reruns, qualification claims, or
shared evidence edits. Use a single explicitly pinned native minimap2.
"""
import argparse
import hashlib
import json
import subprocess
import tempfile
from collections import Counter
from fractions import Fraction
from pathlib import Path

from benchmarks.assembler_bench import branch_data, sam_metrics
from benchmarks.assembler_bench import exact_likelihood_worker as worker
from benchmarks.assembler_bench import read_metrics_archive_publication as archive_pub
from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks.qualification_dsl import RIVALS
from benchmarks.work_evidence import manifest
from benchmarks.work_uncovered_coverage_backfill import require

SCHEMA = "ivanka.uncovered-softclip-proposal.v1"
METHOD = "minimap2_short_read_paired_uncovered_v1"
FLAGS = ("-a", "-x", "sr", "--secondary=no", "-t", "2")
REFERENCE_POLICY = "non-ACGT to N; exact and reverse-complement dedup; sorted canonical orientation"


def fasta(sequences):
    unique = set()
    for seq in sequences:
        seq = "".join(c if c in "ACGT" else "N" for c in seq.upper())
        if seq:
            reverse = seq.translate(str.maketrans("ACGTN", "TGCAN"))[::-1]
            unique.add(min(seq, reverse))
    return "".join(f">c{i}\n{seq}\n" for i, seq in enumerate(sorted(unique))).encode()


def summarize(report, pairs):
    require(report["status"] == "measured", "invalid diagnostic SAM")
    v = report["values"]
    require(type(pairs) is int and pairs >= 0, "invalid original pair count")
    require(v["primary_mapped"] + v["primary_unmapped"] == 2 * pairs,
            "primary records differ from original paired read count")
    numerator, denominator = v["soft_clipped_bases"], v["read_bases"]
    require(0 <= numerator <= denominator, "invalid clipped base counts")
    return {"status": "measured" if denominator else "no_primary_mapped_bases",
            "value": str(Fraction(1000 * numerator, denominator)) if denominator else None,
            "original_pair_count": pairs, "counts": v,
            "denominators": report["denominators"],
            "distributions": report["distributions"],
            "sam_sha256": report["source_sha256"]}


def measure(aligner, paths, reference, pairs, scratch):
    if not reference:
        return {"status": "no_eligible_uncovered_sequence", "value": None}
    with tempfile.TemporaryDirectory(dir=scratch, prefix="softclip-") as directory:
        ref, sam = (Path(directory) / name for name in ("reference.fa", "mapped.sam"))
        ref.write_bytes(reference)
        with sam.open("wb") as stream:
            subprocess.run([str(aligner), *FLAGS, str(ref), *map(str, paths)],
                           stdout=stream, stderr=subprocess.PIPE, check=True, timeout=600)
        result = summarize(sam_metrics.summarize_sam(sam), pairs)
        return {**result, "reference_fasta_sha256": hashlib.sha256(reference).hexdigest(),
                "sam_bytes": sam.stat().st_size}


def measure_case(run, row, sources, aligner, scratch):
    records, memo = [], {}
    common = None
    for tool in RIVALS:
        rec = {"sample": row["alias"], "tool": tool}
        if tool in row.get("failures", []):
            records.append({**rec, "status": "assembly_failed", "value": None})
            continue
        if (row.get("score", {}).get(tool) is None and
                row.get("diagnostics", {}).get(tool, {}).get("covered_alignment_score") is None):
            records.append({**rec, "status": "no_measured_assembly", "value": None})
            continue
        try:
            base = row.get(archive_pub.KEY, {}).get(tool)
            require(base is not None, "no bound prior arm")
            archive_pub.validate_row(run, row, tool, base)
            stage = base["stages"]["uncovered"]
            require(stage["status"] == "measured", "uncovered stage not verified")
            job = {"base": base, "kind": "archive", "stages": ["uncovered"]}
            paths, stages = sources.bind(job)
            pairs = base["sampling"]["original_pair_count"]
            key = (tuple(paths), base["source"]["reads"], pairs)
            if common is None:
                common = key
            require(common == key, "case has inconsistent original input pairs")
            reference = fasta(stages["uncovered"])
            if reference not in memo:
                memo[reference] = measure(aligner, paths, reference, pairs, scratch)
            require(sources.bind(job) == (paths, stages), "source changed during remap")
            rec.update(source=base["source"], uncovered_sha256=stage["source_sha256"],
                       uncovered_provenance=stage["provenance"],
                       calculation_group=hashlib.sha256(
                           reference + json.dumps(base["source"]["reads"],
                                                  sort_keys=True).encode()).hexdigest(),
                       **memo[reference])
        except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            rec.update(status="unavailable", reason=type(exc).__name__, value=None)
        records.append(rec)
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    core.arguments(p)
    p.add_argument("--snapshot-repository", type=Path, required=True)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--aliases", nargs="+", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--registry-versions", type=Path)
    p.add_argument("--aligner", type=Path, required=True)
    p.add_argument("--aligner-sha256", required=True)
    p.add_argument("--scratch", type=Path, required=True)
    a = vars(p.parse_args())
    repo, sha, aliases, out, versions, aligner, pin, scratch = (
        a.pop(k) for k in ("snapshot_repository", "snapshot", "aliases", "out",
                           "registry_versions", "aligner", "aligner_sha256", "scratch"))
    require(aligner.is_absolute() and core.sha(aligner) == pin, "aligner digest differs")
    version = subprocess.check_output([str(aligner), "--version"], text=True).strip()
    data = branch_data.unpack(branch_data.read_local_commit(repo, sha))
    runs = manifest(json.loads(data["runs.json"]))
    known = {r["alias"] for run in runs.values() for r in run["samples"]}
    require(set(aliases) <= known and len(aliases) == len(set(aliases)),
            "unknown or duplicate requested alias")
    sources = worker.Sources(a, a["remap_root"] or a["real_root"], versions_dir=versions)
    for root in (sources.archive.real_root, sources.archive.real_data,
                 sources.archive.synthetic_root, sources.archive.synthetic_data,
                 sources.archive.retries, sources.archive.remap_root):
        if root:
            require(not out.resolve().is_relative_to(root.resolve())
                    and not scratch.resolve().is_relative_to(root.resolve()),
                    "diagnostics must be outside original roots")
    out.mkdir()
    observations = []
    counts = Counter()
    with (out / "cases.jsonl").open("x", buffering=1) as journal:
        for run in runs.values():
            for row in run["samples"]:
                if row["alias"] not in aliases:
                    continue
                group = measure_case(run, row, sources, aligner, scratch)
                observations.extend(group)
                counts.update(r["status"] for r in group)
                journal.write(json.dumps({"sample": row["alias"], "observations": group},
                                         sort_keys=True, allow_nan=False) + "\n")
                print(row["alias"], dict(counts), flush=True)
    require(core.sha(aligner) == pin, "aligner changed during measurement")
    report = {"schema": SCHEMA, "snapshot": sha, "method": METHOD, "flags": FLAGS,
              "binary_sha256": pin, "version": version, "reference_policy": REFERENCE_POLICY,
              "stage": "all eligible uncovered MAX whole-seed sequences",
              "scope": "original_six_rivals", "qualification_claim": False,
              "counts": dict(counts), "observations": observations}
    with (out / "report.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
