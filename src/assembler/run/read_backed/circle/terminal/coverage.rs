//! Sparse original-read k-mer support along one contig.
//!
//! The read index samples every twelfth read window, so one position is a
//! count of indexed occurrences, not a fragment depth. It is still zero
//! exactly across a junction that no read spans, which is the seam signal.

use super::{encode, Reads, K};

/// Half-width of the window averaged around a candidate seam.
const WINDOW: usize = 20;
/// The seam must fall to this fraction of the contig median.
const SEAM_RATIO: f64 = 0.6;
/// Each flank must retain at least this fraction of the median.
const FLANK_RATIO: f64 = 0.5;
/// Keep the cut away from the ends where no flank can be averaged.
const MARGIN: usize = 500;

fn mean(values: &[u32]) -> f64 {
    values.iter().map(|&v| f64::from(v)).sum::<f64>() / values.len().max(1) as f64
}

/// Indexed read occurrences of every contig k-mer.
fn depth(sequence: &[u8], reads: &Reads) -> Option<Vec<u32>> {
    if sequence.len() < K {
        return None;
    }
    Some(
        sequence
            .windows(K)
            .map(|word| {
                encode(word).map_or(0, |key| {
                    reads.index.get(&key).map_or(0, |hits| hits.len() as u32)
                })
            })
            .collect(),
    )
}

/// Deepest interior dip of a support profile, if it is a real seam.
pub(super) fn seam_depth(depth: &[u32]) -> Option<usize> {
    let mut sorted = depth.to_vec();
    sorted.sort_unstable();
    let median = f64::from(sorted[sorted.len() / 2]);
    if median <= 1.0 || depth.len() < 2 * MARGIN {
        return None;
    }
    let mut best: Option<(f64, usize)> = None;
    for position in MARGIN..depth.len() - MARGIN {
        let value = mean(&depth[position - WINDOW..position + WINDOW]);
        if mean(&depth[position - MARGIN..position]) < FLANK_RATIO * median
            || mean(&depth[position..position + MARGIN]) < FLANK_RATIO * median
        {
            continue;
        }
        if best.is_none_or(|(least, _)| value < least) {
            best = Some((value, position));
        }
    }
    let (value, position) = best?;
    (value < SEAM_RATIO * median).then_some(position)
}

/// Deepest interior dip of the sampled read support.
pub(super) fn seam(sequence: &[u8], reads: &Reads) -> Option<usize> {
    seam_depth(&depth(sequence, reads)?)
}
