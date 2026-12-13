//! Diagnostic trace for molecule-majority rank decisions.

/// Report a decision where molecule rank differs from read rank.
#[cfg(feature = "umi-molecule-majority-trace")]
pub(super) fn trace(i: usize, counts: [usize; 4], molecules: [usize; 4], rank: usize) {
    let read = counts
        .iter()
        .position(|n| *n == *counts.iter().max().unwrap())
        .unwrap();
    if rank != read {
        eprintln!(
            "majority-rank-flip at={i} molecule={rank} read={read} \
             counts={counts:?} molecules={molecules:?}"
        );
    }
}

/// No-op in builds without the diagnostic trace.
#[cfg(not(feature = "umi-molecule-majority-trace"))]
pub(super) fn trace(_i: usize, _counts: [usize; 4], _molecules: [usize; 4], _rank: usize) {}
