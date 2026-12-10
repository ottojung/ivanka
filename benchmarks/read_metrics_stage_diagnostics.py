"""Experimental native/proxy versus final read diagnostics on one common sample.

This pure evaluator accepts caller-supplied sequences and already sampled
original pairs, not file paths or production receipts. Stage labels do not
authenticate their provenance. Reports are intentionally not publication
proofs or qualification inputs, and contain no reads, contigs or identifiers.
"""
from dataclasses import asdict
import math

from benchmarks import read_metrics_abundance_complexity as abundance_complexity
from benchmarks import read_metrics_abundance_grouped as grouped_mle
from benchmarks import read_metrics_abundance_mle as model
from benchmarks import read_metrics_continuity as continuity
from benchmarks import read_metrics_exact_budget as budget
from benchmarks import read_metrics_kmer_support as kmer
from benchmarks import read_metrics_oracle as oracle
from benchmarks import read_metrics_paired_consistency as paired
from benchmarks import read_metrics_paired_index as indexed
from benchmarks.assembler_bench import abundance_likelihood as production_mle

SCHEMA = "read-metrics-stage-diagnostics-experimental-v1"
STAGES = {
    "native": "caller_declared_native_fasta",
    "raw_proxy": "caller_declared_historical_prestitch_csv_proxy",
    "covered": "caller_declared_covered_final",
    "uncovered": "caller_declared_uncovered_final",
}
DEFAULT_CELL_BUDGET = 200_000_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def materialize_stage(contigs, cfg):
    """Keep multiplicity through the existing science validation and caps."""
    require(not isinstance(contigs, (str, bytes)), "stage must contain sequences")
    result = []
    bases = 0
    for seq in contigs:
        require(isinstance(seq, str) and bool(seq), "invalid stage sequence")
        bases += len(seq)
        require(bases <= cfg.max_assembly_bases, "stage assembly base budget exceeded")
        result.append(seq)
    return tuple(result)


def fit_summary(report, count, *, n, charge, cell_budget, matrix_limit):
    """Exactly the production solver tolerance, without a production proof."""
    p = {"status": "pending", "pairs": n, "components": count,
         "charged_cells": charge, "cell_budget": cell_budget,
         "matrix_entries": n*count, "matrix_limit": matrix_limit,
         "fit_nll": None, "uniform_nll": None, "held_out_nll": None,
         "fit_gap_total_nats": None, "fold_gaps_total_nats": []}
    production_mle.finish(p, report)
    valid = production_mle.nonnegative
    tol = production_mle.TOLERANCE
    gap = p["fit_gap_total_nats"]
    gaps = p["fold_gaps_total_nats"]
    require(valid(p["uniform_nll"]) and (gap is None or valid(gap))
            and all(g is None or valid(g) for g in gaps),
            "invalid stage fit certificate")
    if p["status"] == "uncertified":
        require(p["fit_nll"] is None and p["held_out_nll"] is None
                and (gap is None or gap > tol) and not gaps,
                "uncertified stage fit has a value")
    else:
        require(p["status"] == "measured" and valid(p["fit_nll"])
                and gap is not None and gap <= tol
                and p["fit_nll"] <= p["uniform_nll"] + 1e-8,
                "invalid certified stage fit")
        if n < 2:
            require(p["held_out_nll"] is None and not gaps,
                    "stage crossfit requires two pairs")
        else:
            require(len(gaps) == min(production_mle.FOLDS, n),
                    "incomplete stage crossfit certificate")
            if all(g is not None and g <= tol for g in gaps):
                require(valid(p["held_out_nll"]), "certified folds lack held-out value")
            else:
                require(p["held_out_nll"] is None, "uncertified fold has held-out value")
    return p


def fitted(contigs, pairs, lengths, cfg, *, cell_budget, matrix_limit):
    # Match the pinned production precedence: no sample, matrix, then work.
    plan = budget.plan(contigs, lengths, cfg, cell_budget)
    require(plan == budget.plan(contigs, lengths, cfg, cell_budget, histogram=True),
            "independent stage work arithmetic differs")
    count, charge, refused = plan
    n = len(pairs)
    status = ("no_reads" if not n else
              "matrix_exceeded" if n*count > matrix_limit else
              "budget_exceeded" if refused else "pending")
    if status != "pending":
        return {"status": status, "pairs": n, "components": count,
                "charged_cells": 0 if status == "matrix_exceeded" else charge,
                "cell_budget": cell_budget, "matrix_entries": n*count,
                "matrix_limit": matrix_limit, "fit_nll": None, "uniform_nll": None,
                "held_out_nll": None, "fit_gap_total_nats": None,
                "fold_gaps_total_nats": [],
                "complexity": {abundance_complexity.SUPPORT_SIZE: None,
                               abundance_complexity.EFFECTIVE_COMPONENTS: None}}
    options = {"max_iterations": production_mle.MAX_ITERATIONS,
               "tolerance": production_mle.TOLERANCE, "folds": production_mle.FOLDS}
    scalar = model.evaluate(contigs, pairs, cfg, cell_budget=cell_budget,
                            max_matrix_entries=matrix_limit, **options)
    require((scalar["pairs"], scalar["components"], scalar["matrix_entries"],
             scalar["charged_cells"]) == (n, count, n*count, charge)
            and scalar["config"] == asdict(cfg) and scalar["noise_fitted"] is False
            and scalar["qualification_claim"] is False,
            "scalar stage fit differs from plan")
    first = fit_summary(scalar, count, n=n, charge=charge,
                        cell_budget=cell_budget, matrix_limit=matrix_limit)
    # Independent complete component readback using table reuse. No
    # truncated candidate placements, including when the fit is refused.
    batches = grouped_mle.marginal_batches([contigs], pairs, cfg,
                                           cell_budget=cell_budget,
                                           max_matrix_entries=matrix_limit)
    batch = next(batches)
    require(len(batch) == 1 and next(batches, None) is None,
            "grouped stage fit roster differs")
    _, logp, _, work, _ = batch[0]
    require(logp.shape == (n, count) and work == charge,
            "grouped stage fit differs from plan")
    second = fit_summary(grouped_mle.fit_report(batch[0], cfg, **options), count,
                         n=n, charge=charge, cell_budget=cell_budget, matrix_limit=matrix_limit)
    require(first == second, "independent stage fit recomputation differs")
    # Descriptive fit complexity from the validated scalar report. It is a
    # separate diagnostic field, not a penalty or a change to any value.
    second["complexity"] = abundance_complexity.validate_report(scalar)
    return second


def support(contigs, pairs, cfg):
    reports = {}
    for name, evaluator in (("kmer", kmer), ("continuity", continuity), ("paired", paired)):
        value = evaluator.evaluate(contigs, pairs, cfg)
        evaluator.validate(value)
        require(value["counts"]["pairs"] == len(pairs)
                and value["config"] == asdict(cfg)
                and value["qualification_claim"] is False, "stage support sample differs")
        reports[name] = value
    require(indexed.evaluate(contigs, pairs, cfg) == reports["paired"],
            "independent paired stage support differs")
    return reports


def evaluate(stages, pairs, cfg=oracle.Config(), *,
             cell_budget=DEFAULT_CELL_BUDGET, matrix_limit=production_mle.MATRIX_LIMIT):
    """Materialize one bounded sample; None is missing, [] is measured empty.

    All values are separate per-stage diagnostics. Fixed likelihood and
    fitted mixture likelihood are distinct models; seeded likelihood is an
    upper bound on the former, not an estimate of the latter. A refused
    exact or fitted calculation never acquires a numeric fallback.
    """
    require(isinstance(stages, dict) and bool(stages)
            and set(stages) <= set(STAGES), "unknown diagnostic stage")
    require(type(cell_budget) is int and 0 <= cell_budget <= production_mle.CELL_BUDGET
            and type(matrix_limit) is int and 0 <= matrix_limit <= production_mle.MATRIX_LIMIT,
            "invalid stage diagnostic bounds")
    # This validation retains original (untrimmed) pairs; each underlying
    # evaluator applies its own pinned adapter handling exactly once.
    pairs, lengths = budget.pair_lengths(pairs, cfg)
    pairs = tuple((tuple(left), tuple(right)) for left, right in pairs)
    present = {k:materialize_stage(v, cfg) for k,v in stages.items() if v is not None}
    production_mle.verify_implementation()
    budgets = [cell_budget]*len(present)
    scalar = budget.evaluate_many(present.values(), pairs, cfg, budgets=budgets)
    grouped = budget.evaluate_many(present.values(), pairs, cfg, budgets=budgets, shared=True)
    require(scalar == grouped, "independent fixed stage recomputation differs")
    exact = dict(zip(present, scalar, strict=True))
    result = {}
    for stage, original in stages.items():
        row = {"provenance": STAGES[stage], "artifact_status": "unavailable" if original is None else "supplied",
               "fixed": None, "fitted": None, "seeded": None, "support": None}
        if original is not None:
            contigs = present[stage]
            fx = exact[stage]
            require(fx["pairs"] == len(pairs) and fx["config"] == asdict(cfg),
                    "fixed stage sample differs")
            # The existing v1 oracle uses the identical sample and fixed
            # viable-uniform model. Do not substitute its bounded exact
            # prefix or its seeded value for an unavailable exact score.
            approx = oracle.evaluate(contigs, pairs, cfg)
            require(approx["counts"]["pairs"] == len(pairs), "seeded stage sample differs")
            upper = approx["values"]["seeded_mean_pair_nll_upper_bound"]
            value = fx["exact_mean_pair_nll"]
            if value is not None and upper is not None:
                require(value <= upper+1e-8, "fixed exact loss exceeds seeded upper bound")
            direct = approx["values"]["oracle_mean_pair_nll"]
            if value is not None and direct is not None:
                require(math.isclose(value, direct, rel_tol=0., abs_tol=1e-8),
                        "factorized stage loss differs from exhaustive oracle")
            row.update(fixed={"status": fx["exact_status"], "mean_pair_nll": value,
                              "pairs": fx["pairs"], "components": fx["components"],
                              "charged_cells": fx["charged_cells"], "cell_budget": cell_budget},
                       seeded={"status": approx["seeded_likelihood_status"],
                               "mean_pair_nll_upper_bound": upper,
                               "pairs": approx["counts"]["pairs"]},
                       fitted=fitted(contigs, pairs, lengths, cfg,
                                     cell_budget=cell_budget, matrix_limit=matrix_limit),
                       support=support(contigs, pairs, cfg))
        result[stage] = row
    production_mle.verify_implementation()
    return {"schema": SCHEMA, "config": asdict(cfg), "sampled_pairs": len(pairs),
            "sample_method": "caller_supplied_already_sampled_pairs",
            "fit_tolerance_total_nats": production_mle.TOLERANCE,
            "fit_max_iterations": production_mle.MAX_ITERATIONS,
            "fit_folds": production_mle.FOLDS, "cell_budget_per_stage": cell_budget,
            "matrix_limit_per_stage": matrix_limit,
            "source_authenticated": False, "publication_eligible": False,
            "qualification_claim": False, "stages": result}
