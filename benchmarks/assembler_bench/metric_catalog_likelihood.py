"""Exact likelihood diagnostics use separate immutable public metric keys."""


def catalog():
    return {stage+"_exact_mean_pair_nll":("Exact negative log likelihood ("+stage+")","nats / pair")
            for stage in ("covered","uncovered")}


def explanations(*, legacy_description=False):
    return {stage+"_exact_mean_pair_nll":(
        "Calculated on all final whole-seed MAX MiCall consensus sequences at "
        +("100×" if stage=="covered" else "1×")+" minimum coverage. "
        +("Common deterministic sample of at most 1,000 original pairs, with terminal standard-adapter trimming. "
          if legacy_description else
          "Experimental. Common deterministic sample of at most 1,000 original pairs, with exact terminal "
          "standard-adapter prefixes of at least 12 nt removed. ")+
        "Mean negative log probability in the fixed uniform viable consensus, fragment and strand model "
        "with Phred substitution errors and a 1% noise component. Sums every feasible fragment, without "
        "seed truncation or fitted abundance or indel parameters. Ordinary floating-point arithmetic.",
        "Sum of full marginal negative log likelihoods / all sampled original pairs; "
        "unavailable when no pairs, unverified source, or exact computation budget exceeded.",
        "MiCall whole-seed MAX at "+("100×" if stage=="covered" else "1×"),"lower")
        for stage in ("covered","uncovered")}
