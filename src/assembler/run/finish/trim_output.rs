/// Keep only the entries selected by `keep`, then trim shared terminal
/// sequence from the kept suffix while leaving the protected seed prefix
/// byte-identical.
#[cfg(feature = "trim-shared-experiment")]
pub(crate) fn kept(contigs: &[Vec<u8>], keep: &[usize], protected: usize) -> Vec<Vec<u8>> {
    let mut kept = keep.iter().map(|&i| contigs[i].clone()).collect::<Vec<_>>();
    let seeds = keep.iter().filter(|&&i| i < protected).count();
    super::super::super::ranking::trim_shared(&mut kept, seeds);
    kept
}

#[cfg(not(feature = "trim-shared-experiment"))]
pub(crate) fn kept(contigs: &[Vec<u8>], keep: &[usize], _protected: usize) -> Vec<Vec<u8>> {
    keep.iter().map(|&i| contigs[i].clone()).collect()
}
