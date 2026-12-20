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
/// clamped to [`COPY_CAP`] under the `umi-copy-clamp` experiment or its
/// extension-only attribution arm.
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
