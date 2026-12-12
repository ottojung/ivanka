use super::HashMap;

/// Copies of one placement that still count as independent evidence. A design
/// constant fixed in the predeclaration before any case was generated, not
/// fitted to results: a placement copied far past this is amplification
/// dominated, while a molecule seen once or a few times is not.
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
        Self { support, copies }
    }

    /// Whether `key` is supported by two independent placements.
    ///
    /// With molecule identity: two placements from different molecules at
    /// different coordinates, each at most [`COPY_CAP`] copies. One amplified
    /// molecule cannot vouch for independent fragment evidence, and two
    /// molecules at one coordinate are one placement observed twice.
    /// Without molecule identity the same test applies to coordinates alone;
    /// copies at one coordinate stay merged even across molecules, which can
    /// only remove evidence, never manufacture it.
    pub(crate) fn admissible(&self, key: u64) -> bool {
        #[cfg(feature = "fragment-signature-experiment")]
        return super::fragment::admissible(self, key);
        #[cfg(not(feature = "fragment-signature-experiment"))]
        self.independent_by_molecule(key)
    }

    #[cfg(not(feature = "fragment-signature-experiment"))]
    fn independent_by_molecule(&self, key: u64) -> bool {
        let Some(entries) = self.support.get(&key) else {
            return false;
        };
        let count = |molecule: u32, at: u64| self.copies.get(&(molecule, at)).copied().unwrap_or(0);
        entries.iter().enumerate().any(|(i, &(molecule, at))| {
            count(molecule, at) <= COPY_CAP
                && entries[i + 1..].iter().any(|&(other, there)| {
                    molecule != other && at != there && count(other, there) <= COPY_CAP
                })
        })
    }
}
