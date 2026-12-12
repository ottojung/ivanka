mod cap;
mod trace;

pub(super) use cap::COPY_CAP;
pub(super) use trace::admissible_traced;

/// Two distinct molecules at distinct placements, neither amplification
/// dominated. The placement is the read's alignment start on the contig (the
/// matched suffix length up to the constant contig length), so equal
/// placements of different molecules stay one coordinate.
pub(super) fn admissible(placements: &mut [(u32, u64)]) -> bool {
    #[cfg(feature = "umi-multimolecule-strand-experiment")]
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
                copies <= COPY_CAP
                    && grouped[i + 1..].iter().any(|&(other, there, count)| {
                        molecule != other && at != there && count <= COPY_CAP
                    })
            });
    }
    #[cfg(not(feature = "umi-multimolecule-strand-experiment"))]
    {
        let _ = placements;
        true
    }
}

#[cfg(all(test, feature = "umi-multimolecule-strand-experiment"))]
mod tests;
