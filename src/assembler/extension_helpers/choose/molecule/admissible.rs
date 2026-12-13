/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. The same predeclared design constant as the seed
/// gate, including the mutually exclusive `umi-copy-cap-*` sensitivity sweep.
#[cfg(feature = "umi-extension-coordinate-gate")]
const COPY_CAP: u32 = if cfg!(feature = "umi-copy-cap-16") {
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

/// Two distinct molecules at distinct placements, neither amplification
/// dominated. The placement is the read's alignment start on the contig (the
/// matched suffix length up to the constant contig length), so equal
/// placements of different molecules stay one coordinate.
pub(super) fn admissible(placements: &mut [(u32, u64)]) -> bool {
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
                copies <= COPY_CAP
                    && grouped[i + 1..].iter().any(|&(other, there, count)| {
                        molecule != other && at != there && count <= COPY_CAP
                    })
            });
    }
    #[cfg(not(feature = "umi-extension-coordinate-gate"))]
    {
        let _ = placements;
        true
    }
}

#[cfg(all(test, feature = "umi-extension-coordinate-gate"))]
mod tests;
