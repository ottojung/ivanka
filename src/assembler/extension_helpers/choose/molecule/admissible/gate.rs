//! The coordinate admissibility test itself.

use super::{evidence, COPY_CAP};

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
                evidence(copies) <= COPY_CAP
                    && grouped[i + 1..].iter().any(|&(other, there, count)| {
                        molecule != other
                            && evidence(count) <= COPY_CAP
                            && (at != there
                                || (cfg!(feature = "umi-extension-singleton-coordinate")
                                    && copies == 1
                                    && count == 1))
                    })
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

    fn over(molecule: u32, at: u64) -> Vec<(u32, u64)> {
        let mut placements = vec![(3, 10); COPY_CAP as usize + 1];
        placements.push((molecule, at));
        placements
    }

    #[test]
    fn clamp_keeps_over_cap_placements_as_evidence() {
        assert!(gate(&mut over(4, 11)));
        assert!(!gate(&mut over(4, 10)));
        assert!(!gate(&mut over(3, 11)));
    }
}
