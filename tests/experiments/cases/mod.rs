mod clonal;
mod default_case;
mod indep;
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
