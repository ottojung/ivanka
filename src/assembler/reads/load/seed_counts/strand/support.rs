use super::clamp::evidence;
use super::HashMap;

/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. A design constant fixed in the predeclaration before
/// any case was generated, not fitted to results: a placement copied far past
/// this is amplification-dominated, while a molecule seen once or a few times
/// is not. The primary value is 64; the `umi-copy-cap-*` features are the
/// mutually exclusive predeclared sensitivity sweep around it.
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

/// Sealed coordinate evidence: per-k-mer distinct placements plus the global
/// copy count of every placement.
pub(crate) struct Coordinates {
    pub(super) support: HashMap<u64, Vec<(u32, u64)>>,
    pub(super) copies: HashMap<(u32, u64), u32>,
}

impl Coordinates {
    pub(crate) fn new(
        support: HashMap<u64, Vec<(u32, u64)>>,
        copies: HashMap<(u32, u64), u32>,
    ) -> Self {
        #[cfg(feature = "umi-decision-trace")]
        super::trace::distribution(&copies);
        Self { support, copies }
    }

    /// Distinct (molecule, coordinate) placements supporting `key`.
    #[cfg(feature = "umi-copy-seed-independent")]
    pub(crate) fn entries(&self, key: u64) -> &[(u32, u64)] {
        self.support.get(&key).map_or(&[], Vec::as_slice)
    }

    /// True when `key` has two placements from different molecules at
    /// different coordinates, each with at most [`COPY_CAP`] copies. One
    /// amplified molecule cannot vouch for independent fragment evidence, and
    /// two molecules at one coordinate are one placement observed twice.
    pub(crate) fn admissible(&self, key: u64) -> bool {
        let Some(entries) = self.support.get(&key) else {
            return false;
        };
        let count = |molecule: u32, at: u64| self.copies.get(&(molecule, at)).copied().unwrap_or(0);
        entries.iter().enumerate().any(|(i, &(molecule, at))| {
            evidence(count(molecule, at)) <= COPY_CAP
                && entries[i + 1..].iter().any(|&(other, there)| {
                    molecule != other && at != there && evidence(count(other, there)) <= COPY_CAP
                })
        })
    }
}
