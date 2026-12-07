//! Keep the original output whenever the experimental reopening cannot
//! recover a substantial independently observed terminal tract.
use super::{circle, island, tiling, trimming, Entry, Reads, K};

pub(super) fn entries(
    index: usize,
    sequence: &[u8],
    depth: &[u32],
    reads: &Reads,
    native_len: usize,
    repaired: bool,
    paired: bool,
) -> (Vec<Entry>, usize) {
    let trim = circle::terminal_prefix_trim(sequence, reads);
    let (sequence, depth) = trimming::terminal_prefix(sequence, depth, trim);
    let header = format!(">ivanka_{} len={}", index + 1, sequence.len());
    if repaired {
        eprintln!("IVANKA_READ_BACKED_REOPENED_CYCLE len={}", sequence.len());
    }
    let (start, end) = island::bounds(sequence, depth);
    let selected = tiling::partition(
        &header,
        &sequence[start..end],
        &depth[start..end.saturating_sub(K - 1).max(start)],
    );
    let recovered =
        circle::recover_entries(selected, repaired, sequence, reads, native_len, paired);
    (recovered, trim)
}

pub(in super::super) fn select(
    index: usize,
    original: &[u8],
    depth: &[u32],
    reads: &Reads,
) -> Vec<Entry> {
    if let Some((sequence, depth)) = circle::repair(original, depth, reads) {
        return entries(index, &sequence, &depth, reads, original.len(), true, false).0;
    }
    if let Some((sequence, depth)) = circle::repair_redundant(original, depth, reads) {
        let (candidate, trim) =
            entries(index, &sequence, &depth, reads, original.len(), true, true);
        // The near-cycle period was established by an exact 256-base repeated
        // prefix. Require at least that much independently recovered sequence.
        if candidate.len() == 1 && candidate[0].1.len() + trim >= sequence.len() + 256 {
            return candidate;
        }
        eprintln!("IVANKA_REOPENED_CYCLE_FALLBACK insufficient_terminal_witness");
    }
    entries(index, original, depth, reads, original.len(), false, false).0
}
