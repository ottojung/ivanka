use super::{rc, KmerCounts, Reads, K};

/// Overhanging reads at `sequence`'s end, extended by unanimous consensus.
/// Only reads overlapping the end by at least `anchor` bases count: shorter
/// overlaps lie inside sequence repeated elsewhere in the contig, so such a
/// read may belong to the other copy (for example the other terminal repeat).
pub(super) fn terminal(sequence: &[u8], reads: &Reads, max: usize, anchor: usize) -> Vec<u8> {
    let mut hits = reads.cached_overhangs(sequence).to_vec();
    hits.retain(|hit| usize::from(hit.start) >= anchor);
    let (suffixes, ids) = reads.overhang_view(&hits);
    super::consensus::extend(&suffixes, &ids, max)
}

/// One polish step at the right end; empty when no overlap can anchor a read.
/// It stops before the first base whose 31-mer the contig already holds: a
/// polished end adds new sequence, it never walks back into the contig.
pub(super) fn right(sequence: &[u8], reads: &Reads, budget: usize) -> Vec<u8> {
    let mut counts = KmerCounts::of(sequence);
    let Some(anchor) = counts.right_overlap(sequence, reads.max_read_len) else {
        return Vec::new();
    };
    let mut step = terminal(sequence, reads, budget, anchor);
    let tail = &sequence[sequence.len().saturating_sub(K - 1)..];
    let mut joined = tail.to_vec();
    joined.extend_from_slice(&step);
    let keep = (0..step.len())
        .find(|&i| !counts.insert_new(&joined[i..i + tail.len() + 1]))
        .unwrap_or(step.len());
    step.truncate(keep);
    step
}

/// One polish step at the left end, returned in the contig's orientation.
pub(super) fn left(sequence: &[u8], reads: &Reads, budget: usize) -> Vec<u8> {
    let flipped = rc(sequence);
    rc(&right(&flipped, reads, budget))
}
