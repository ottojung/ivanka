use super::HashMap;

/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. A design constant fixed in the predeclaration before
/// any case was generated, not fitted to results: a placement copied far past
/// this is amplification-dominated, while a molecule seen once or a few times
/// is not. The dense positive panel bounds it from above and the sparse
/// jackpot negative from below in the predeclared experiment.
pub(super) const COPY_CAP: u32 = 64;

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
            count(molecule, at) <= COPY_CAP
                && entries[i + 1..].iter().any(|&(other, there)| {
                    molecule != other && at != there && count(other, there) <= COPY_CAP
                })
        })
    }
}
