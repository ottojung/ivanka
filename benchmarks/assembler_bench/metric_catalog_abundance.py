"""Experimental abundance MLE and held-out-weight likelihood diagnostics."""


def catalog():
    return {stage+"_"+key:(name+" ("+stage+")","nats / pair")
            for stage in ("covered","uncovered")
            for key,name in (("abundance_fitted_mean_pair_nll","Abundance-fitted negative log likelihood"),
                             ("abundance_cross_fitted_mean_pair_nll","Abundance cross-fitted negative log likelihood"),
                             ("abundance_uniform_mean_pair_nll","Abundance uniform-weight negative log likelihood"))}


def explanations(*, legacy_description=False):
    # Wording before the rigor-audit revision is retained verbatim behind
    # legacy_description so signed snapshots carrying it stay readable
    # (see site_validation).
    out={}
    for stage in ("covered","uncovered"):
        coverage="100×" if stage=="covered" else "1×"
        prefix=("Experimental. Final whole-seed MAX MiCall consensus at "+coverage+
                " minimum coverage, common sample of at most 1,000 original pairs. "
                "Full marginal over every feasible placement with Phred substitution errors, "
                "fixed 1% noise and noise fallback for infeasible components. ")
        if not legacy_description:
            prefix+=("Uniform over every feasible fragment (either orientation, "
                     "fragment lengths 100–800 nt, every start); Phred qualities "
                     "clamped to Q2–Q60, observed N bases marginalised out, and "
                     "terminal adapter prefixes of at least 12 nt removed first. ")
        denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, budget refusal, no pairs or uncertified optimization."
        if not legacy_description:
            denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, budget or matrix-size refusal, no pairs or uncertified optimization."
        fitted_suffix="Fits nonnegative contig weights to these same reads. Numerical global objective gap at most 0.000001 nats on the full sample; not exact-real arithmetic. Can assign zero weight to extraneous contigs."
        if not legacy_description:
            fitted_suffix="Fits nonnegative contig weights to these same reads. Numerical global objective gap at most 0.000001 nats in total on the full sample (not per pair); not exact-real arithmetic. Can assign zero weight to extraneous contigs."
        cross_suffix="Scores each pair with weights fitted on other folds of the same sample. All training fits must reach the numerical tolerance. Assembly itself may have used the held-out reads; this is not a held-out assembly test."
        if not legacy_description:
            cross_suffix="Scores each pair with weights fitted without that pair's fold (the sample is split into up to five folds). All training fits must reach the numerical tolerance. Assembly itself may have used the held-out reads; this is not a held-out assembly test."
        uniform_denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, a budget refusal or no pairs. Unlike the fitted values, an uncertified fit does not make this unavailable, because the weights are fixed."
        if not legacy_description:
            uniform_denom="Sum of negative log likelihoods / all sampled original pairs; unavailable for missing source, a budget or matrix-size refusal or no pairs. Unlike the fitted values, an uncertified fit does not make this unavailable, because the weights are fixed."
        source="MiCall whole-seed MAX at "+coverage
        out[stage+"_abundance_fitted_mean_pair_nll"]=(prefix+fitted_suffix,denom,source,"lower")
        out[stage+"_abundance_cross_fitted_mean_pair_nll"]=(prefix+cross_suffix,denom+" Requires at least two pairs.",source,"lower")
        out[stage+"_abundance_uniform_mean_pair_nll"]=(
            prefix+"Scores each pair with the same fixed weight on every component contig (equal weights; with no components, the pure-noise value), so no weights are fitted. The fitted value for the same reconstruction and reads is never worse than this value. Extra sequences dilute the equal weights, so unlike the fitted value this cannot assign them zero weight.",
            uniform_denom,source,"lower")
    return out
