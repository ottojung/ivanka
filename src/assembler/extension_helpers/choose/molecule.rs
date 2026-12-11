use super::fork::detect;
use super::Fork;
use std::collections::HashSet;

/// Molecule-aware consensus. The read majority still chooses every base and
/// fork exactly as the ordinary path; only admissibility changes: a base is
/// accepted when its read count or its distinct-molecule count, in solid
/// units, reaches the coverage floor, and enough distinct molecules support
/// it. The multi-molecule experiment requires two (the singleton experiment
/// one), so one amplified molecule cannot pose as independent fragment
/// support; amplified copies of it cannot multiply support either way.
pub(crate) fn choose_extension_molecules(
    overhangs: &[impl AsRef<[u8]>],
    molecules: &[u32],
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
) -> (Vec<u8>, Option<Fork>) {
    const SOLID: usize = 15;
    let bases = [b'A', b'C', b'G', b'T'];
    let mut out = Vec::new();
    let mut fork = None;
    let mut remaining: Vec<(&[u8], u32)> = overhangs
        .iter()
        .zip(molecules)
        .map(|(suffix, &molecule)| (suffix.as_ref(), molecule))
        .collect();
    for i in 0..max_extension {
        let mut counts = [0usize; 4];
        let mut mols: [HashSet<u32>; 4] = Default::default();
        for &(suffix, molecule) in &remaining {
            if let Some(j) = suffix
                .get(i)
                .and_then(|b| bases.iter().position(|x| x == b))
            {
                counts[j] += 1;
                mols[j].insert(molecule);
            }
        }
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        let rank = counts.iter().position(|n| *n == sorted[0]).unwrap();
        if sorted[0].max(SOLID * mols[rank].len()) < min_cov
            || sorted[0] < min_ratio.saturating_mul(sorted[1])
            || mols[rank].len() < 1 + usize::from(cfg!(feature = "umi-multimolecule-experiment"))
        {
            break;
        }
        let base = bases[rank];
        if fork.is_none() {
            fork = detect(counts, rank, i, min_cov);
        }
        out.push(base);
        remaining.retain(|(suffix, _)| suffix.get(i) == Some(&base));
    }
    (out, fork)
}
