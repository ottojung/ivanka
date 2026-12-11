/// Copies of one (molecule, coordinate) placement that still count as
/// independent evidence. A design constant fixed in the predeclaration before
/// any case was generated, not fitted to results: a placement copied far past
/// this is amplification-dominated, while a molecule seen once or a few times
/// is not. The dense positive panel bounds it from above and the sparse
/// jackpot negative from below in the predeclared experiment.
pub(crate) const COPY_CAP: u32 = 64;

/// True when the support contains two observations with a different molecule,
/// a different coordinate and at most [`COPY_CAP`] copies each. One amplified
/// molecule cannot vouch for independent fragment evidence, and two molecules
/// at one coordinate are one placement observed twice.
pub(crate) fn admissible(support: &[(u32, u64, u32)]) -> bool {
    support
        .iter()
        .enumerate()
        .any(|(i, &(molecule, at, copies))| {
            copies <= COPY_CAP
                && support[i + 1..].iter().any(|&(other, there, count)| {
                    molecule != other && at != there && count <= COPY_CAP
                })
        })
}
