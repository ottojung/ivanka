use super::geometry;
use std::collections::HashSet;

/// Per-position base tallies supporting one extension step.
#[derive(Default)]
pub(super) struct Tally {
    pub(super) counts: [usize; 4],
    mols: [HashSet<u32>; 4],
    placements: [Vec<(u32, u64)>; 4],
}

impl Tally {
    pub(super) fn new() -> Self {
        Self::default()
    }

    /// Observe one overhang at extension position `at`.
    pub(super) fn observe(&mut self, suffix: &[u8], molecule: u32, at: usize) {
        const BASES: [u8; 4] = [b'A', b'C', b'G', b'T'];
        let Some(j) = suffix
            .get(at)
            .and_then(|b| BASES.iter().position(|x| x == b))
        else {
            return;
        };
        self.counts[j] += 1;
        self.mols[j].insert(molecule);
        self.placements[j].push((molecule, suffix.len() as u64));
    }

    /// Read-majority rank and runner-up count, matching the ordinary tie
    /// order (lowest base index wins ties).
    pub(super) fn rank(&self) -> (usize, usize) {
        let rank = (0..4)
            .min_by_key(|&j| (std::cmp::Reverse(self.counts[j]), j))
            .unwrap();
        let runner_up = (0..4)
            .filter(|&j| j != rank)
            .map(|j| self.counts[j])
            .max()
            .unwrap();
        (rank, runner_up)
    }

    /// Molecule support for base `j` in solid units, never below read count.
    pub(super) fn support(&self, j: usize) -> usize {
        self.counts[j].max(15 * self.mols[j].len())
    }

    /// Coordinate admissibility for base `j`.
    pub(super) fn admissible(&self, j: usize) -> bool {
        geometry::admissible(&self.placements[j])
    }
}

#[cfg(test)]
mod tests;
