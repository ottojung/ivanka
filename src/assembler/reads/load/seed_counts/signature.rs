//! Seed support from read-only fragment signatures.
//!
//! Amplification copies one original fragment many times, so one fragment
//! signature can carry hundreds of read pairs while an independent fragment
//! carries one. Requiring two distinct signatures, each at most the shared
//! copy cap, keeps only evidence that two original fragments rather than one
//! amplified fragment support a seed. Two molecules sharing a fragment
//! coordinate are indistinguishable without a UMI and stay merged, which is
//! conservative.

use super::{count_sampled_seed_kmers, sampled, HashMap};

/// Solid read-count unit shared with ordinary seed counting.
const SOLID: u32 = 15;

pub(in super::super) fn collect(seqs: &[Vec<u8>], audit: bool) -> HashMap<u64, u32> {
    let mut counts = HashMap::new();
    for read in sampled(seqs) {
        count_sampled_seed_kmers(read, &mut counts);
    }
    let coordinates = super::strand::collect(seqs, &[]);
    for (key, count) in &mut counts {
        if !coordinates.admissible(*key) {
            *count = 0;
        }
    }
    if !audit {
        counts.retain(|_, n| *n >= SOLID);
    }
    counts
}
