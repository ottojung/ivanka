use super::Reads;
use std::collections::HashSet;

/// One molecule stands for one solid unit of evidence: the assembler's
/// existing solidity threshold. Amplified copies of one molecule never add
/// molecule support, and read support is never reduced.
#[cfg(feature = "umi-molecule-experiment")]
pub(crate) const SOLID_SUPPORT: usize = 15;

/// Overhang ids are FASTQ read indices, two reads per pair, while molecule
/// labels are stored once per pair. Looking a read id up directly would read
/// a neighbour pair's label (or none) and silently disable the molecule rule.
#[cfg(feature = "umi-molecule-experiment")]
fn pair_of_read(read: u32) -> usize {
    read as usize / 2
}

impl Reads {
    /// Representative UB:Z token per dense molecule id, indexed by that id.
    /// Empty when the library carries no valid UMI tokens.
    pub(crate) fn molecule_umis(&self) -> &[String] {
        &self.molecule_umis
    }

    /// Distinct-molecule ids for read ids, one per input entry. Empty when the
    /// library carries no valid UMI tokens or the experiment feature is off.
    pub(crate) fn molecule_ids(&self, reads: &[u32]) -> Vec<u32> {
        #[cfg(feature = "umi-molecule-experiment")]
        {
            if self.molecules.is_empty() {
                return Vec::new();
            }
            reads
                .iter()
                .filter_map(|&read| self.molecules.get(pair_of_read(read)).copied())
                .collect()
        }
        #[cfg(not(feature = "umi-molecule-experiment"))]
        {
            let _ = reads;
            Vec::new()
        }
    }

    /// Read-count support raised to molecule support in solid units.
    pub(crate) fn solid_support(&self, reads: &HashSet<u32>) -> usize {
        #[cfg(feature = "umi-molecule-experiment")]
        {
            if !self.molecules.is_empty() {
                let molecules: HashSet<u32> = reads
                    .iter()
                    .filter_map(|&read| self.molecules.get(pair_of_read(read)).copied())
                    .collect();
                return reads.len().max(SOLID_SUPPORT * molecules.len());
            }
        }
        reads.len()
    }
}

#[cfg(test)]
mod tests;
