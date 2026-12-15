use super::fork::detect;
use super::Fork;
use std::collections::HashSet;

mod admissible;
use admissible::admissible;

/// Molecule-aware consensus. The read majority still chooses every base and
/// fork exactly as the ordinary path; only admissibility changes: a base is
/// accepted when its read count or its distinct-molecule count, in solid
/// units, reaches the coverage floor. One molecule can therefore vouch for
/// its own fragment, while amplified copies of it cannot multiply support.
pub(crate) fn choose_extension_molecules(
    overhangs: &[impl AsRef<[u8]>],
    molecules: &[u32],
    molecule_umis: &[String],
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
) -> (Vec<u8>, Option<Fork>) {
    const SOLID: usize = 15;
    let bases = [b'A', b'C', b'G', b'T'];
    let (mut out, mut fork) = (Vec::new(), None);
    let mut remaining: Vec<(&[u8], u32)> = overhangs
        .iter()
        .zip(molecules)
        .map(|(suffix, &molecule)| (suffix.as_ref(), molecule))
        .collect();
    for i in 0..max_extension {
        let mut counts = [0usize; 4];
        let mut mols: [HashSet<u32>; 4] = Default::default();
        let mut placements: [Vec<(u32, u64)>; 4] = Default::default();
        for &(suffix, molecule) in &remaining {
            if let Some(j) = suffix
                .get(i)
                .and_then(|b| bases.iter().position(|x| x == b))
            {
                counts[j] += 1;
                mols[j].insert(molecule);
                placements[j].push((molecule, suffix.len() as u64));
            }
        }
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        let rank = counts.iter().position(|n| *n == sorted[0]).unwrap();
        if sorted[0].max(SOLID * mols[rank].len()) < min_cov
            || sorted[0] < min_ratio.saturating_mul(sorted[1])
            || !admissible(&mut placements[rank], molecule_umis)
        {
            break;
        }
        fork = fork.or_else(|| detect(counts, rank, i, min_cov));
        out.push(bases[rank]);
        remaining.retain(|(suffix, _)| suffix.get(i) == Some(&bases[rank]));
    }
    (out, fork)
}
