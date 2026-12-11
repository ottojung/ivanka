//! Order-independent union-containment consolidation.
//!
//! A candidate can be redundant against the union of several retained
//! contigs even when no single contig covers it. Withholding it is safe only
//! when the retained union also explains every original read pair the
//! candidate explains, so the caller still runs its exact junction test.

/// Read-backed overlap measure for the guarded arm; identity when the guard
/// experiment is off. Keeping the feature switch here leaves the selection
/// loop free of conditional bindings.
pub(super) fn guard(
    seq: &[u8],
    retained: &[Vec<u8>],
    shared: usize,
    short_shadow: bool,
    valid: usize,
    union_shadow: bool,
) -> (usize, bool, bool) {
    #[cfg(feature = "guard-u-experiment")]
    {
        let _ = (shared, short_shadow);
        super::pair_shadow::guard_shared(seq, retained, valid, union_shadow)
    }
    #[cfg(not(feature = "guard-u-experiment"))]
    {
        let _ = (seq, retained, valid, union_shadow);
        (shared, short_shadow, union_shadow)
    }
}

/// Union-shadow consolidation is feature-gated because it broadens when the
/// existing read-pair junction test runs. Seeds and audited haplotypes are
/// never withheld, and absent reads fail open.
pub(super) fn redundant(
    (is_seed, valid, unauditable): (bool, usize, bool),
    (shared, short_shadow, union_shadow, consult): (usize, bool, bool, bool),
    reads: bool,
) -> bool {
    if is_seed || valid == 0 || unauditable {
        return false;
    }
    if shared * 20 >= valid * 19 || short_shadow {
        return true;
    }
    let union =
        cfg!(feature = "union-consolidation-experiment") && union_shadow && consult && reads;
    if union {
        eprintln!("IVANKA_UNION_REDUNDANT shared={shared} valid={valid}");
    }
    union
}
