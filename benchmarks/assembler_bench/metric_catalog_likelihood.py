"""Exact likelihood diagnostics use separate immutable public metric keys."""

# Published sample sentences, oldest first. The first signed snapshot
# predates the experimental label and the exact adapter-prefix rule.
_SAMPLES = (
    "Common deterministic sample of at most 1,000 original pairs, with "
    "terminal standard-adapter trimming. ",
    "Experimental. Common deterministic sample of at most 1,000 original pairs, "
    "with exact terminal standard-adapter prefixes of at least 12 nt removed. ",
)
# Published model sentences, oldest first. Each later revision only names
# constants that the implementation already enforced.
_MODELS = (
    "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
    "with Phred substitution errors and a 1% noise component. Sums every feasible fragment, without "
    "seed truncation or fitted abundance or indel parameters. Ordinary floating-point arithmetic.",
    "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
    "with Phred substitution errors (qualities clamped to Q2–Q60; observed N bases marginalised out), "
    "fragment lengths 100–800 nt, and a 1% noise component. Sums every feasible fragment, without "
    "seed truncation or fitted abundance or indel parameters. Ordinary floating-point arithmetic.",
    "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
    "with Phred substitution errors (qualities clamped to Q2–Q60; observed N bases marginalised out; "
    "ambiguous consensus bases emit uniform ACGT), fragment lengths from max(100 nt, the longer "
    "trimmed mate) through 800 nt and never beyond the contig, and a 1% noise component. Sums every "
    "feasible fragment, without seed truncation or fitted abundance or indel parameters. Ordinary "
    "floating-point arithmetic.",
)
# Sample and model sentence per published revision, oldest first.
_REVISIONS = {
    "first": (_SAMPLES[0], _MODELS[0]),
    "adapter_prefix": (_SAMPLES[1], _MODELS[0]),
    "model_constants": (_SAMPLES[1], _MODELS[1]),
    "current": (_SAMPLES[1], _MODELS[2]),
}


def catalog():
    return {stage+"_exact_mean_pair_nll":("Exact negative log likelihood ("+stage+")","nats / pair")
            for stage in ("covered","uncovered")}


def explanations(*, revision=None, legacy_description=False, prior_description=False):
    """Current catalogue text, or one exact published prior revision.

    ``legacy_description`` is the first signed snapshot's wording;
    ``prior_description`` is the adapter-prefix revision that followed it.
    ``revision`` selects any published revision by name and cannot be
    combined with those historical aliases.
    """
    if revision is not None:
        if legacy_description or prior_description:
            raise ValueError("ambiguous exact likelihood wording revision")
        if revision not in _REVISIONS:
            raise ValueError("unknown exact likelihood wording revision")
    else:
        revision = ("first" if legacy_description else
                    "adapter_prefix" if prior_description else "current")
    sample, model = _REVISIONS[revision]
    return {stage+"_exact_mean_pair_nll":(
        "Calculated on all final whole-seed MAX MiCall consensus sequences at "
        +("100×" if stage=="covered" else "1×")+" minimum coverage. "
        +sample+model,
        "Sum of full marginal negative log likelihoods / all sampled original pairs; "
        "unavailable when no pairs, unverified source, or exact computation budget exceeded.",
        "MiCall whole-seed MAX at "+("100×" if stage=="covered" else "1×"),"lower")
        for stage in ("covered","uncovered")}
