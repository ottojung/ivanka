/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. A design constant fixed in the predeclaration before
/// any case was generated, not fitted to results: a placement copied far past
/// this is amplification-dominated, while a molecule seen once or a few times
/// is not. The primary value is 64; the `umi-copy-cap-*` features are the
/// mutually exclusive predeclared sensitivity sweep around it.
pub(super) const COPY_CAP: u32 = if cfg!(feature = "umi-copy-cap-16") {
    16
} else if cfg!(feature = "umi-copy-cap-20") {
    20
} else if cfg!(feature = "umi-copy-cap-24") {
    24
} else if cfg!(feature = "umi-copy-cap-28") {
    28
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

#[cfg(all(
    test,
    any(
        feature = "umi-copy-cap-20",
        feature = "umi-copy-cap-24",
        feature = "umi-copy-cap-28"
    )
))]
mod tests {
    #[test]
    fn new_cap_sweep_wires_the_exact_value() {
        let expected = if cfg!(feature = "umi-copy-cap-20") {
            20
        } else if cfg!(feature = "umi-copy-cap-24") {
            24
        } else {
            28
        };
        assert_eq!(super::COPY_CAP, expected);
    }
}
