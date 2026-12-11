use super::fork::detect;
use super::Fork;
mod geometry;
mod tally;

/// Molecule-aware consensus. The read majority still chooses every base and
/// fork exactly as the ordinary path; only admissibility changes: a base is
/// accepted when its read count or its distinct-molecule count, in solid
/// units, reaches the coverage floor. The coordinate experiment additionally
/// requires two distinct molecules observed at distinct fragment coordinates,
/// so one amplified molecule and a coordinate collision cannot pose as
/// independent fragment support.
pub(crate) fn choose_extension_molecules(
    overhangs: &[impl AsRef<[u8]>],
    molecules: &[u32],
    min_cov: usize,
    min_ratio: usize,
    max_extension: usize,
) -> (Vec<u8>, Option<Fork>) {
    const BASES: [u8; 4] = [b'A', b'C', b'G', b'T'];
    let mut out = Vec::new();
    let mut fork = None;
    let mut remaining: Vec<(&[u8], u32)> = overhangs
        .iter()
        .zip(molecules)
        .map(|(suffix, &molecule)| (suffix.as_ref(), molecule))
        .collect();
    for i in 0..max_extension {
        let mut tally = tally::Tally::new();
        for &(suffix, molecule) in &remaining {
            tally.observe(suffix, molecule, i);
        }
        let (rank, runner_up) = tally.rank();
        if tally.support(rank) < min_cov
            || tally.counts[rank] < min_ratio.saturating_mul(runner_up)
            || !tally.admissible(rank)
        {
            break;
        }
        let base = BASES[rank];
        if fork.is_none() {
            fork = detect(tally.counts, rank, i, min_cov);
        }
        out.push(base);
        remaining.retain(|(suffix, _)| suffix.get(i) == Some(&base));
    }
    (out, fork)
}
