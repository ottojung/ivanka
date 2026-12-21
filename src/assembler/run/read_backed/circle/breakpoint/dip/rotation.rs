use super::Reads;

/// Candidate cuts are this many equal steps across the dip interval.
const STEPS: usize = 8;

/// Pick the reopened rotation whose ends recover the most independently
/// witnessed terminal sequence. Ties keep the earliest candidate, and an
/// unextendable interval keeps the original dip center.
pub(super) fn choose(
    sequence: &[u8],
    overlap: usize,
    low: usize,
    high: usize,
    reads: &Reads,
    original: usize,
) -> usize {
    let size = sequence.len().saturating_sub(overlap);
    let (mut best, mut most) = (original, 0);
    for step in 0..=STEPS {
        let cut = low + (high - low) * step / STEPS;
        if cut >= size {
            break;
        }
        let mut linear = Vec::with_capacity(size);
        linear.extend_from_slice(&sequence[cut..size]);
        linear.extend_from_slice(&sequence[..cut]);
        let added = super::super::super::terminal::witness(&mut linear, reads, overlap);
        if added > most {
            (best, most) = (cut, added);
        }
    }
    best
}
