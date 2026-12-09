mod boundary;
mod clonal;
mod default_case;
mod indep;
mod ordering;
mod phase;

pub(super) use super::mas::{extend_contig, Dedup, Params};

/// MAS3: the sealed molecule-aware arm (anchor dedup, at least three
/// distinct anchor loci with consensus cover three).
pub(super) fn mas3() -> Params {
    Params {
        dedup: Dedup::Anchor,
        min_pairs: 3,
        min_cover: 3,
        ..Params::default()
    }
}

/// One pair whose anchor mate ends at the contig end (150) starting at
/// `anchor`; the other mate overlaps it by at least 25 bp, so every
/// suffix starts at truth[150].
pub(super) fn anchored_pair(truth: &[u8], anchor: usize, other: usize) -> (Vec<u8>, Vec<u8>) {
    (truth[anchor..150].to_vec(), truth[other..270].to_vec())
}

/// Repeats of the three anchor loci starting at 0, 5 and 10.
pub(super) fn three_anchor_pairs(truth: &[u8], reps: usize) -> Vec<(Vec<u8>, Vec<u8>)> {
    let mut pairs = Vec::new();
    for (anchor, other) in [(0, 120), (5, 122), (10, 125)] {
        pairs.extend(vec![anchored_pair(truth, anchor, other); reps]);
    }
    pairs
}

/// Deterministic pseudo-random DNA for unit-scale controls only (not a
/// synthetic cohort truth; assembly never sees it as a reference).
pub(super) fn truth(seed: u64, len: usize) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((x >> 33) & 3) as usize]
        })
        .collect()
}
