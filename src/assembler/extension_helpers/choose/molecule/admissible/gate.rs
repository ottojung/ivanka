//! The coordinate admissibility test itself.

use super::linked;

/// Two distinct molecules at distinct placements, neither amplification
/// dominated. The placement is the read's alignment start on the contig (the
/// matched suffix length up to the constant contig length), so equal
/// placements of different molecules stay one coordinate.
pub(super) fn gate(placements: &mut [(u32, u64)]) -> bool {
    #[cfg(feature = "umi-extension-coordinate-gate")]
    {
        placements.sort_unstable();
        let mut grouped: Vec<(u32, u64, u32)> = Vec::new();
        for &(molecule, at) in placements.iter() {
            match grouped.last_mut() {
                Some((last, there, copies)) if *last == molecule && *there == at => {
                    *copies += 1;
                }
                _ => grouped.push((molecule, at, 1)),
            }
        }
        return grouped
            .iter()
            .enumerate()
            .any(|(i, &(molecule, at, copies))| {
                grouped[i + 1..]
                    .iter()
                    .any(|&(other, there, count)| linked(molecule, at, copies, other, there, count))
            });
    }
    #[cfg(not(feature = "umi-extension-coordinate-gate"))]
    {
        let _ = placements;
        true
    }
}

#[cfg(all(test, feature = "umi-copy-clamp"))]
mod tests {
    use super::*;

    #[test]
    fn clamp_keeps_over_cap_placements_as_evidence() {
        let mut one = vec![(3, 10); 2048];
        one.push((4, 11));
        assert!(gate(&mut one));
        let mut same = vec![(3, 10); 2048];
        same.push((4, 10));
        assert!(!gate(&mut same));
        let mut molecule = vec![(3, 10); 2048];
        molecule.push((3, 11));
        assert!(!gate(&mut molecule));
    }
}
