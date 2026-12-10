"""Exact likelihood diagnostics use separate immutable public metric keys."""

# Published sample sentences, oldest first. The first signed snapshot
# predates the experimental label and the exact adapter-prefix rule.
_SAMPLES = (
    "Common deterministic sample of at most 1,000 original pairs, with "
    "terminal standard-adapter trimming. ",
    "Experimental. Common deterministic sample of at most 1,000 original pairs, "
    "with exact terminal standard-adapter prefixes of at least 12 nt removed. ",
)
# Published model sentences, oldest first. The current text names the fixed
# model constants that the public website already documents.
_MODELS = (
    "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
    "with Phred substitution errors and a 1% noise component. Sums every feasible fragment, without "
    "seed truncation or fitted abundance or indel parameters. Ordinary floating-point arithmetic.",
    "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
    "with Phred substitution errors (qualities clamped to Q2–Q60; observed N bases marginalised out), "
    "fragment lengths 100–800 nt, and a 1% noise component. Sums every feasible fragment, without "
    "seed truncation or fitted abundance or indel parameters. Ordinary floating-point arithmetic.",
)


def catalog():
    return {stage+"_exact_mean_pair_nll":("Exact negative log likelihood ("+stage+")","nats / pair")
            for stage in ("covered","uncovered")}


def explanations(*, legacy_description=False, prior_description=False):
    """Current catalogue text, or one exact published prior revision.

    ``legacy_description`` is the first signed snapshot's wording;
    ``prior_description`` is the adapter-prefix revision that followed it.
    Each revision is returned verbatim and they are never combined.
    """
    if legacy_description and prior_description:
        raise ValueError("ambiguous exact likelihood wording revision")
    sample = _SAMPLES[0 if legacy_description else 1]
    model = _MODELS[0 if legacy_description or prior_description else 1]
    return {stage+"_exact_mean_pair_nll":(
        "Calculated on all final whole-seed MAX MiCall consensus sequences at "
        +("100×" if stage=="covered" else "1×")+" minimum coverage. "
        +sample+model,
        "Sum of full marginal negative log likelihoods / all sampled original pairs; "
        "unavailable when no pairs, unverified source, or exact computation budget exceeded.",
        "MiCall whole-seed MAX at "+("100×" if stage=="covered" else "1×"),"lower")
        for stage in ("covered","uncovered")}
