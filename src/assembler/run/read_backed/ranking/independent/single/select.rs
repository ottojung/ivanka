#[cfg(feature = "near-copy-tiebreak-experiment")]
use super::near_copy;
use super::{choice, supplement, Reads, Selected, Statistics};
pub(in super::super) fn choose(
    contigs: &[Vec<u8>],
    reads: &Reads,
    stats: &Statistics,
    eligible: &[bool],
    primary: usize,
    sequence: &[u8],
    masks: &[u16],
) -> Vec<Selected> {
    let mut picked = choice::additional(masks, eligible, primary, 15);
    #[cfg(feature = "near-copy-tiebreak-experiment")]
    near_copy::prefer(&mut picked, contigs, masks, eligible, primary);
    let mut result = picked
        .into_iter()
        .map(|index| Selected {
            index,
            repair_cycle: false,
        })
        .collect::<Vec<_>>();
    if result.is_empty() {
        result.extend(supplement(
            contigs, reads, stats, eligible, primary, sequence, masks,
        ));
    }
    result
}
