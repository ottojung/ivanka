/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. A design constant fixed in the predeclaration before
/// any case was generated, not fitted to results. The primary value is 64; the
/// `umi-copy-cap-*` features are the mutually exclusive sensitivity sweep.
pub(super) const COPY_CAP: u32 = if cfg!(feature = "umi-copy-cap-16") {
    16
} else if cfg!(feature = "umi-copy-cap-32") {
    32
} else if cfg!(feature = "umi-copy-cap-96") {
    96
} else if cfg!(feature = "umi-copy-cap-128") {
    128
} else if cfg!(feature = "umi-copy-cap-256") {
    256
} else if cfg!(feature = "umi-copy-cap-512") {
    512
} else if cfg!(feature = "umi-copy-cap-1024") {
    1024
} else {
    64
};

/// Copies that count as evidence: the raw count by default, or the count
/// clamped to [`COPY_CAP`] under `umi-copy-clamp` or its extension-only arm.
pub(super) fn evidence(copies: u32) -> u32 {
    if cfg!(any(
        feature = "umi-copy-clamp",
        feature = "umi-copy-extension-clamp"
    )) {
        copies.min(COPY_CAP)
    } else {
        copies
    }
}

/// Whether a pair keeps an unamplified anchor. Under anchored relief an
/// over-cap group can corroborate a base only with a group that is within the
/// cap on its own, so two amplification-dominated groups never pair up.
fn anchored(a: u32, b: u32) -> bool {
    #[cfg(feature = "umi-copy-extension-anchor-experiment")]
    {
        return a <= COPY_CAP || b <= COPY_CAP;
    }
    #[cfg(not(feature = "umi-copy-extension-anchor-experiment"))]
    {
        let _ = (a, b);
        true
    }
}

/// One admissible pair: distinct molecules at distinct placements, neither
/// beyond the cap, and under anchored relief at least one within it.
pub(super) fn linked(am: u32, aa: u64, ac: u32, bm: u32, ba: u64, bc: u32) -> bool {
    am != bm
        && evidence(ac) <= COPY_CAP
        && evidence(bc) <= COPY_CAP
        && anchored(ac, bc)
        && (aa != ba
            || (cfg!(feature = "umi-extension-singleton-coordinate") && ac == 1 && bc == 1))
}
