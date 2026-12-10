"""Experimental abundance MLE and held-out-weight likelihood diagnostics."""


def catalog():
    return {stage+"_"+key:(name+" ("+stage+")","nats / pair")
            for stage in ("covered","uncovered")
            for key,name in (("abundance_fitted_mean_pair_nll","Abundance-fitted negative log likelihood"),
                             ("abundance_cross_fitted_mean_pair_nll","Abundance cross-fitted negative log likelihood"),
                             ("abundance_uniform_mean_pair_nll","Abundance uniform-weight negative log likelihood"))}

# Placement sentence per published revision. The rigor audit added model
# constants; the later revision added the longer-mate and contig bounds and
# the handling of ambiguous consensus bases. Both were already enforced.
_PLACEMENTS = {
    "legacy": "",
    "rigor_audit": (
        "Uniform over every feasible fragment (either orientation, "
        "fragment lengths 100–800 nt, every start); Phred qualities "
        "clamped to Q2–Q60, observed N bases marginalised out, and "
        "terminal adapter prefixes of at least 12 nt removed first. "),
    "current": (
        "Uniform over every feasible fragment (either orientation, "
        "fragment lengths from max(100 nt, the longer trimmed mate) through "
        "800 nt and never beyond the contig, every start); Phred qualities "
        "clamped to Q2–Q60, observed N bases marginalised out, ambiguous "
        "consensus bases emitting uniform ACGT, and terminal adapter prefixes "
        "of at least 12 nt removed first. "),
}


def explanations(*, revision=None, legacy_description=False):
    """Current catalogue text, or an exact published prior revision.

    ``legacy_description`` selects the pre-rigor-audit wording. The
    rigor-audit revision that followed is ``revision="rigor_audit"``; it is
    retained because signed snapshots may carry it. Revisions are never
    combined.
    """
    if revision is not None:
        if legacy_description:
            raise ValueError("ambiguous abundance likelihood wording revision")
        if revision not in _PLACEMENTS:
            raise ValueError("unknown abundance likelihood wording revision")
    else:
        revision = "legacy" if legacy_description else "current"
    rigorous = revision != "legacy"
    out={}
    for stage in ("covered","uncovered"):
        coverage="100×" if stage=="covered" else "1×"
        prefix=("Experimental. Final whole-seed MAX MiCall consensus at "+coverage+
                " minimum coverage, common sample of at most 1,000 original pairs. "
                "Full marginal over every feasible placement with Phred substitution errors, "
                "fixed 1% noise and noise fallback for infeasible components. "
                +_PLACEMENTS[revision])
        denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, budget refusal, no pairs or uncertified optimization."
        if rigorous:
            denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, budget or matrix-size refusal, no pairs or uncertified optimization."
        fitted_suffix="Fits nonnegative contig weights to these same reads. Numerical global objective gap at most 0.000001 nats on the full sample; not exact-real arithmetic. Can assign zero weight to extraneous contigs."
        if rigorous:
            fitted_suffix="Fits nonnegative contig weights to these same reads. Numerical global objective gap at most 0.000001 nats in total on the full sample (not per pair); not exact-real arithmetic. Can assign zero weight to extraneous contigs."
        cross_suffix="Scores each pair with weights fitted on other folds of the same sample. All training fits must reach the numerical tolerance. Assembly itself may have used the held-out reads; this is not a held-out assembly test."
        if rigorous:
            cross_suffix="Scores each pair with weights fitted without that pair's fold (the sample is split into up to five folds). All training fits must reach the numerical tolerance. Assembly itself may have used the held-out reads; this is not a held-out assembly test."
        uniform_denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, a budget refusal or no pairs. Unlike the fitted values, an uncertified fit does not make this unavailable, because the weights are fixed."
        if rigorous:
            uniform_denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, a budget or matrix-size refusal or no pairs. Unlike the fitted values, an uncertified fit does not make this unavailable, because the weights are fixed."
        source="MiCall whole-seed MAX at "+coverage
        out[stage+"_abundance_fitted_mean_pair_nll"]=(prefix+fitted_suffix,denom,source,"lower")
        out[stage+"_abundance_cross_fitted_mean_pair_nll"]=(prefix+cross_suffix,denom+" Requires at least two pairs.",source,"lower")
        out[stage+"_abundance_uniform_mean_pair_nll"]=(
            prefix+"Scores each pair with the same fixed weight on every component contig (equal weights; with no components, the pure-noise value), so no weights are fitted. The fitted value for the same reconstruction and reads is never worse than this value. Extra sequences dilute the equal weights, so unlike the fitted value this cannot assign them zero weight.",
            uniform_denom,source,"lower")
    return out
