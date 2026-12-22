"""Score a hidden run like the open physical rows and write only numbers.

Reads the folders that `hidden_run.py` wrote, computes each arm's metrics
with the open benchmark's own functions (the six diagnostics of
`work_candidate_synthetic_diagnostics.calculate` and the rival weight input
of `weighted_alignment.read_evidence`), builds the qualification panel and
evaluates the catalogue on it. The hidden samples form their own panel, as
physical rows; the open cohorts are not pooled in. The maybe-normalized
alignment score is not written: the catalogue derives it (0 on physical rows).

    PX_EXACT_COVERAGE_MODULE=... python -m benchmarks.blind.hidden_export RUN_DIR OUT_DIR \
        --aligner minimap2 --aligner-sha256 SHA --aligner-version VERSION

OUT_DIR gets panel.json (numbers per sample and arm, samples named H0001...)
and verdicts.json. No sequence, name or path is written.
"""
import argparse
import hashlib
import json
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from benchmarks import read_metrics_continuity, read_metrics_exact_budget, read_metrics_kmer_support
from benchmarks import uncovered_consensus
from benchmarks.assembler_bench import continuity_support, exact_likelihood, kmer_support
from benchmarks.assembler_bench.px_exact_source import calculator
from benchmarks.compressed_tables import open_table
from benchmarks.qualification_dsl import Panel, rational
from benchmarks.qualifications import CATALOGUE
from benchmarks.read_metrics_oracle import Config, original_pair_sample
from benchmarks.weighted_alignment import read_evidence, validate_evidence
from benchmarks.work_candidate_synthetic_diagnostics import base_proof
from benchmarks.work_exact_coverage import longest_uncovered
from benchmarks.work_rival_coverage_bundle import validate_counts
from benchmarks.work_uncovered_coverage_backfill import calculate_group
from benchmarks.work_uncovered_softclips import fasta, measure

QUALIFICATIONS = ("QA+", "QR0", "QR+", "QT0", "QT+", "QMET+")


def _raw(folder):
    with open_table(Path(folder) / "conseq_all.csv") as stream:
        return stream.read().encode()


def diagnostics(folder, reads, aligner, scratch):
    """The open physical diagnostics of one arm's final uncovered table."""
    raw = _raw(folder)
    sha = hashlib.sha256(raw).hexdigest()
    binding = {"uncovered_sha256": sha}
    cfg = Config()
    seqs = [s for _, s in uncovered_consensus.whole_seed_rows(raw, uncovered=True).values()]
    pairs, total = original_pair_sample(*reads, cfg.max_pairs)
    base = base_proof(binding, total, len(pairs))
    out = {}
    result, = read_metrics_exact_budget.evaluate_many([seqs], pairs, cfg,
                                                       budgets=[exact_likelihood.CELL_BUDGET])
    value = exact_likelihood.validate(exact_likelihood.make_proof(base, "uncovered", result),
                                      base, "uncovered")
    if value is not None:
        out["likelihood"] = rational(value)
    c = continuity_support.validate(continuity_support.make_proof(
        base, "uncovered", read_metrics_continuity.evaluate(seqs, pairs, cfg)), base, "uncovered")
    k = kmer_support.validate(kmer_support.make_proof(
        base, "uncovered", read_metrics_kmer_support.evaluate(seqs, pairs, cfg)), base, "uncovered")
    for key, value in (("continuity", c["longest_supported_segment_nt"]),
                       ("kmer_precision", k["molecule_kmer_precision"]),
                       ("kmer_recall", k["molecule_kmer_recall"])):
        if value is not None:
            out[key] = rational(value)
    selected = longest_uncovered(raw, sha)
    if selected:
        coverage = calculate_group(calculator(), reads, [selected])[selected]
        if coverage["status"] == "calculated":
            out["exact_coverage"] = validate_counts(coverage)
    clip = measure(aligner, reads, fasta(seqs), total, scratch)
    if clip["status"] == "measured":
        v = clip["counts"]
        out["soft_clip_count"] = Fraction(1000 * v["soft_clipped_bases"], v["read_bases"])
    return out, sha


def arm_metrics(sample_dir, arm, aligner, scratch):
    case = json.loads((sample_dir / arm / "case.json").read_text())
    if case.get("status") != "success":
        return {"status": "failed", "metrics": {}}
    reads = [sample_dir / "case" / "reads" / f"R{i}.fastq.gz" for i in (1, 2)]
    metrics, sha = diagnostics(sample_dir / arm, reads, aligner, scratch)
    metrics["covered_alignment"] = Fraction(case["score"])
    if case.get("peak_rss_bytes"):
        metrics["peak_ram"] = case["peak_rss_bytes"]
    user = (case.get("kernel") or {}).get("kernel_instructions_user")
    if type(user) is int and user > 0:
        metrics["retired_instructions"] = user
    if arm != "ivanka":
        inputs = json.loads((sample_dir / "input.json").read_text())
        proof = read_evidence(sample_dir / arm, image=case["image"],
                              input_sha256=inputs["r1_sha256"], final_sha256=sha)
        metrics["unmapped_to_covered_fraction"] = rational(validate_evidence(proof))
    return {"status": "success", "metrics": {k: str(v) if isinstance(v, Fraction) else v
                                             for k, v in metrics.items()}}


def build_panel(run_dir, aligner, scratch):
    ids, rows = [], []
    for sample_dir in sorted(p for p in Path(run_dir).iterdir() if p.is_dir()):
        sid = f"H{int(sample_dir.name) + 1:04d}"
        arms = {arm.name: arm_metrics(sample_dir, arm.name, aligner, scratch)
                for arm in sorted(sample_dir.iterdir())
                if arm.is_dir() and (arm / "case.json").is_file()}
        ids.append(sid)
        rows.append({"id": sid, "arms": arms})
    return {"physical": ids, "synthetic": [], "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--aligner", required=True)
    parser.add_argument("--aligner-sha256", required=True)
    parser.add_argument("--aligner-version", required=True)
    args = parser.parse_args()
    if (hashlib.sha256(Path(args.aligner).read_bytes()).hexdigest() != args.aligner_sha256
            or subprocess.check_output([args.aligner, "--version"], text=True).strip()
            != args.aligner_version):
        parser.error("the soft-clip aligner differs from its pin")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="hidden-export-") as scratch:
        panel = build_panel(args.run_dir, args.aligner, scratch)
    (args.out_dir / "panel.json").write_text(json.dumps(panel, indent=1, sort_keys=True) + "\n")
    parsed = Panel.parse(panel)
    verdicts = {name: CATALOGUE[name].evaluate(parsed) for name in QUALIFICATIONS}
    (args.out_dir / "verdicts.json").write_text(
        json.dumps(verdicts, indent=1, sort_keys=True, default=str) + "\n")
    print(json.dumps({name: verdicts[name].get("status") if isinstance(verdicts[name], dict)
                      else str(verdicts[name]) for name in QUALIFICATIONS}))


if __name__ == "__main__":
    main()
