/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. The same predeclared design constant as the seed
/// gate, including the mutually exclusive `umi-copy-cap-*` sensitivity sweep.
pub(crate) const COPY_CAP: u32 = if cfg!(feature = "umi-copy-cap-16") {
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
