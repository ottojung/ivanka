/// Copies of one (molecule, placement) that still count as independent
/// evidence. The same predeclared design constant as the seed gate, including
/// the mutually exclusive `umi-copy-cap-*` sensitivity sweep.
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
