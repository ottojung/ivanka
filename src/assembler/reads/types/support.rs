use super::Reads;
use std::collections::HashSet;

/// One molecule stands for one solid unit of evidence: the assembler's
/// existing solidity threshold. Amplified copies of one molecule never add
/// molecule support, and read support is never reduced.
#[cfg(feature = "umi-molecule-experiment")]
pub(crate) const SOLID_SUPPORT: usize = 15;

impl Reads {
    /// Distinct-molecule ids for pair ids, one per input entry. Empty when the
    /// library carries no valid UMI tokens or the experiment feature is off.
    pub(crate) fn molecule_ids(&self, pairs: &[u32]) -> Vec<u32> {
        #[cfg(feature = "umi-molecule-experiment")]
        {
            if self.molecules.is_empty() {
                return Vec::new();
            }
            pairs
                .iter()
                .filter_map(|&pair| self.molecules.get(pair as usize).copied())
                .collect()
        }
        #[cfg(not(feature = "umi-molecule-experiment"))]
        {
            let _ = pairs;
            Vec::new()
        }
    }

    /// Read-count support raised to molecule support in solid units.
    pub(crate) fn solid_support(&self, pairs: &HashSet<u32>) -> usize {
        #[cfg(feature = "umi-molecule-experiment")]
        {
            if !self.molecules.is_empty() {
                let molecules: HashSet<u32> = pairs
                    .iter()
                    .filter_map(|&pair| self.molecules.get(pair as usize).copied())
                    .collect();
                return pairs.len().max(SOLID_SUPPORT * molecules.len());
            }
        }
        pairs.len()
    }
}

#[cfg(test)]
mod tests;
