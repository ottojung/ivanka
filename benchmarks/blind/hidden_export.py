"""Score a hidden run like the open physical rows and write only numbers.

Reads the folders that `hidden_run.py` wrote, computes each counted arm's
metrics with the open benchmark's own functions (the diagnostics of
`work_candidate_synthetic_diagnostics.calculate`, with its one likelihood
retry at the larger exact budget, and the rival weight input of
`weighted_alignment.read_evidence`), builds the qualification panel and
evaluates on it both the catalogue and the open work graph's own physical
gates (P0, P2, P3, P4 and P5: candidate runs, candidate metrics wherever
rivals have them, the diagnostic panel and evidence completeness). The
hidden samples form their own panel, as physical rows; the open cohorts are
not pooled in. The maybe-normalized alignment score is not written: the
catalogue derives it (0 on physical rows).

    PX_EXACT_COVERAGE_MODULE=... python -m benchmarks.blind.hidden_export RUN_DIR OUT_DIR \\
        --aligner minimap2 --aligner-sha256 SHA --aligner-version VERSION

OUT_DIR gets panel.json (numbers per sample and arm, samples named H0001...),
verdicts.json (gates and qualifications), missing.json (which metric could
not be computed for which H-id and arm, and the exception's type) and
provenance.json (source commit, images, pins). No sequence, name or path is
written.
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
from benchmarks.assembler_bench.exact_cache import SOURCE_SHA256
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
from benchmarks.workplan import GRAPH, Context

QUALIFICATIONS = ("QA+", "QR0", "QR+", "QT0", "QT+", "QMET+")
# The open work graph's gates that apply to physical rows, local checks only
# (P1 is synthetic; Admission, Manifest and the facts do not apply here).
GATES = ("P0", "P2", "P3", "P4", "P5")
STATUS = {"measured": "success", "assembler_failure": "failed",
          "infrastructure_unavailable": "missing"}


def _raw(folder):
    with open_table(Path(folder) / "conseq_all.csv") as stream:
        return stream.read().encode()


def _likelihood(base, seqs, pairs, cfg):
    """Primary exact budget, then one retry at the larger limit (Intent 025 rule 6)."""
    result, = read_metrics_exact_budget.evaluate_many([seqs], pairs, cfg,
                                                       budgets=[exact_likelihood.CELL_BUDGET])
    proof = exact_likelihood.make_proof(base, "uncovered", result)
    value = exact_likelihood.validate(proof, base, "uncovered")
    if value is None and proof["status"] == "budget_exceeded":
        result, = read_metrics_exact_budget.evaluate_many(
            [seqs], pairs, cfg, budgets=[exact_likelihood.RETRY_CELL_BUDGET])
        retry = exact_likelihood.make_proof(base, "uncovered", result, prior_refusal=proof)
        value = exact_likelihood.validate(retry, base, "uncovered")
        proof = retry
    return value, proof["status"]


def diagnostics(folder, reads, aligner, scratch, missing):
    """The open physical diagnostics of one arm's final uncovered table."""
    raw = _raw(folder)
    sha = hashlib.sha256(raw).hexdigest()
    binding = {"uncovered_sha256": sha}
    cfg = Config()
    seqs = [s for _, s in uncovered_consensus.whole_seed_rows(raw, uncovered=True).values()]
    pairs, total = original_pair_sample(*reads, cfg.max_pairs)
    base = base_proof(binding, total, len(pairs))
    out = {}

    def attempt(name, compute):
        try:
            compute()
        except Exception as exc:  # recorded as missing evidence, never a number
            missing[name] = type(exc).__name__

    def likelihood():
        value, status = _likelihood(base, seqs, pairs, cfg)
        if value is None:
            # Intent 025 rule 6: refused at both budgets resolves as not_applicable.
            missing["likelihood"] = ("refused_at_both_budgets" if status == "budget_exceeded"
                                     else str(status))
        else:
            out["likelihood"] = rational(value)

    def continuity_and_kmers():
        c = continuity_support.validate(continuity_support.make_proof(
            base, "uncovered", read_metrics_continuity.evaluate(seqs, pairs, cfg)), base, "uncovered")
        k = kmer_support.validate(kmer_support.make_proof(
            base, "uncovered", read_metrics_kmer_support.evaluate(seqs, pairs, cfg)), base, "uncovered")
        for key, value in (("continuity", c["longest_supported_segment_nt"]),
                           ("kmer_precision", k["molecule_kmer_precision"]),
                           ("kmer_recall", k["molecule_kmer_recall"])):
            if value is not None:
                out[key] = rational(value)

    def coverage():
        selected = longest_uncovered(raw, sha)
        if selected:
            result = calculate_group(calculator(), reads, [selected])[selected]
            if result["status"] == "calculated":
                out["exact_coverage"] = validate_counts(result)

    def clips():
        clip = measure(aligner, reads, fasta(seqs), total, scratch)
        if clip["status"] == "measured":
            v = clip["counts"]
            out["soft_clip_count"] = Fraction(1000 * v["soft_clipped_bases"], v["read_bases"])

    exact_likelihood.verify_implementation()
    continuity_support.verify_implementation()
    kmer_support.verify_implementation()
    attempt("likelihood", likelihood)
    attempt("continuity_kmer", continuity_and_kmers)
    attempt("exact_coverage", coverage)
    attempt("soft_clip_count", clips)
    return out, sha


def arm_metrics(sample_dir, arm, aligner, scratch, missing):
    case = json.loads((sample_dir / arm / "case.json").read_text())
    status = STATUS.get(case.get("outcome"), "missing")
    if status != "success":
        return {"status": status, "metrics": {}}
    folder = sample_dir / arm / f"grant-{case['counted_grant']}"
    reads = [sample_dir / "case" / "reads" / f"R{i}.fastq.gz" for i in (1, 2)]
    metrics, sha = diagnostics(folder, reads, aligner, scratch, missing)
    metrics["covered_alignment"] = Fraction(case["score"])
    peak = case.get("peak_sampled_rss_bytes")
    if case.get("ram_origin") and type(peak) is int and peak > 0:
        metrics["peak_ram"] = peak
    else:
        missing["peak_ram"] = "no_completed_whole_tree_sample"
    user = (case.get("kernel") or {}).get("kernel_instructions_user")
    if type(user) is int and user > 0:
        metrics["retired_instructions"] = user
    else:
        missing["retired_instructions"] = "no_kernel_instruction_count"
    if arm != "ivanka":
        try:
            inputs = json.loads((sample_dir / "input.json").read_text())
            proof = read_evidence(folder, image=case["image"], input_sha256=inputs["r1_sha256"],
                                  final_sha256=case["output_sha256"]["conseq.csv"])
            metrics["unmapped_to_covered_fraction"] = rational(validate_evidence(proof))
        except Exception as exc:
            missing["unmapped_to_covered_fraction"] = type(exc).__name__
    return {"status": "success", "metrics": {k: str(v) if isinstance(v, Fraction) else v
                                             for k, v in metrics.items()}}


def build_panel(run_dir, aligner, scratch, missing=None):
    missing = {} if missing is None else missing
    ids, rows = [], []
    for sample_dir in sorted(p for p in Path(run_dir).iterdir()
                             if p.is_dir() and p.name.isdigit()):
        sid = f"H{int(sample_dir.name) + 1:04d}"
        arms = {}
        for arm in sorted(sample_dir.iterdir()):
            if arm.is_dir() and (arm / "case.json").is_file():
                gaps = {}
                arms[arm.name] = arm_metrics(sample_dir, arm.name, aligner, scratch, gaps)
                if gaps:
                    missing.setdefault(sid, {})[arm.name] = gaps
        ids.append(sid)
        rows.append({"id": sid, "arms": arms})
    return {"physical": ids, "synthetic": [], "rows": rows}


def resolutions(run_dir, missing):
    """P5 resolutions the open procedure grants from the same records.

    An assembler failure resolves its execution obligation as
    irreducible_assembler_failure (Intent 025 rule 2); a likelihood refused
    at both exact budgets is not_applicable (rule 6). Nothing else resolves.
    """
    out = {}
    for sample_dir in sorted(p for p in Path(run_dir).iterdir() if p.is_dir() and p.name.isdigit()):
        sid = f"H{int(sample_dir.name) + 1:04d}"
        for arm in sorted(sample_dir.iterdir()):
            if (arm / "case.json").is_file():
                case = json.loads((arm / "case.json").read_text())
                if case.get("outcome") == "assembler_failure":
                    out[(sid, arm.name, "execution")] = "irreducible_assembler_failure"
                if missing.get(sid, {}).get(arm.name, {}).get("likelihood") == "refused_at_both_budgets":
                    out[(sid, arm.name, "likelihood")] = "not_applicable"
    return out


def verdicts(panel, resolved=None):
    parsed = Panel.parse(panel)
    context = Context(panel=parsed, resolutions=resolved or {})
    gates = {name: GRAPH.nodes[name].check(context) for name in GATES}
    qualifications = {name: CATALOGUE[name].evaluate(parsed) for name in QUALIFICATIONS}
    return {"gates": gates, "qualifications": qualifications}


def provenance(run_dir, args):
    images = sorted({(arm.name, json.loads((arm / "case.json").read_text()).get("image"))
                     for sample in Path(run_dir).iterdir() if sample.is_dir()
                     for arm in sample.iterdir() if (arm / "case.json").is_file()})
    commit = getattr(args, "source_commit", None) or subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True, cwd=Path(__file__).parent).strip()
    return {"source_commit": commit, "images": [{"arm": a, "image": i} for a, i in images],
            "aligner_sha256": args.aligner_sha256, "aligner_version": args.aligner_version,
            "exact_coverage_source_sha256": SOURCE_SHA256,
            "scoring_rule": "docs/bench/blind-test.md#scoring-rule-locked"}


def summary(report, missing):
    return {"missing_metrics": sum(len(m) for arms in missing.values() for m in arms.values()),"gates": {name: bool(g["done"]) for name, g in report["gates"].items()},
            "qualifications": {name: {"status": q.get("status"), "complete": q.get("complete")}
                               if isinstance(q, dict) else str(q)
                               for name, q in report["qualifications"].items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--aligner", required=True)
    parser.add_argument("--aligner-sha256", required=True)
    parser.add_argument("--aligner-version", required=True)
    parser.add_argument("--source-commit",
                        help="the source commit, for a source tree without git (the sandbox bundle)")
    args = parser.parse_args()
    if (hashlib.sha256(Path(args.aligner).read_bytes()).hexdigest() != args.aligner_sha256
            or subprocess.check_output([args.aligner, "--version"], text=True).strip()
            != args.aligner_version):
        parser.error("the soft-clip aligner differs from its pin")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    missing = {}
    with tempfile.TemporaryDirectory(prefix="hidden-export-") as scratch:
        panel = build_panel(args.run_dir, args.aligner, scratch, missing)
    report = verdicts(panel, resolutions(args.run_dir, missing))
    for name, doc in (("panel", panel), ("verdicts", report), ("missing", missing),
                      ("provenance", provenance(args.run_dir, args))):
        (args.out_dir / f"{name}.json").write_text(
            json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n")
    print(json.dumps(summary(report, missing)))


if __name__ == "__main__":
    main()
