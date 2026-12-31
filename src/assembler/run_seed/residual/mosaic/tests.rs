//! The unsupported-block rule at its exact limits (output lock, audit B).
use super::{rc, reject, Reads, K};

fn dna(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(0x9e3779b97f4a7c15) | 1;
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((state >> 33) & 3) as usize]
        })
        .collect()
}

/// A fresh contig that starts with `shared` letters of the kept contig.
fn fresh(shared: usize) -> (Vec<u8>, Vec<u8>) {
    let kept = dna(1, shared);
    let mut fresh = kept.clone();
    fresh.extend(dna(2, 400));
    (kept, fresh)
}

/// One pair whose first read is `read`.
fn reads(read: &[u8]) -> Reads {
    let mate = dna(3, 150);
    Reads::from_indexed_seqs(vec![read.to_vec(), rc(read), mate.clone(), rc(&mate)])
}

#[test]
fn a_shared_block_of_exactly_300_letters_needs_a_spanning_read() {
    let none = Reads::from_indexed_seqs(vec![]);
    let (kept, f) = fresh(300);
    assert!(reject(&none, &[kept], &f));
    let (kept, f) = fresh(299);
    assert!(!reject(&none, &[kept], &f));
}

#[test]
fn a_read_ending_one_word_past_the_junction_spans_it() {
    let (kept, f) = fresh(300);
    // One word on each side of the junction at 300, and nothing more.
    assert!(!reject(
        &reads(&f[300 - K..300 + K]),
        std::slice::from_ref(&kept),
        &f
    ));
    assert!(reject(&reads(&f[300 - K..300 + K - 1]), &[kept], &f));
}
