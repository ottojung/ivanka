//! Ranking limits at their exact values (output lock, audit B).
use super::rank::span_favorites;
use super::{supported_snv_alternative, FastMap};

fn dna(mut x: u64, len: usize) -> Vec<u8> {
    let mut next = || {
        x = x
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        b"ACGT"[(x >> 33) as usize % 4]
    };
    (0..len).map(|_| next()).collect()
}

#[test]
fn three_output_slots_leave_no_room_for_a_span_favourite() {
    let short = dna(11, 1000);
    let long = [short.as_slice(), &dna(13, 10)].concat();
    let candidates = vec![(0, (short, 10)), (1, (long, 10))];
    assert!(span_favorites(&candidates, 3, 0).is_empty());
    assert_eq!(
        span_favorites(&candidates, 4, 0)
            .into_iter()
            .collect::<Vec<_>>(),
        [1]
    );
    // A favourite backed by a single read still counts.
    let one = vec![
        (0, (candidates[0].1 .0.clone(), 1)),
        (1, (candidates[1].1 .0.clone(), 1)),
    ];
    assert_eq!(
        span_favorites(&one, 4, 0).into_iter().collect::<Vec<_>>(),
        [1]
    );
}

#[test]
fn a_kept_contig_of_another_length_is_no_snv_witness() {
    let seq = dna(17, 200);
    let mut sampled = FastMap::default();
    sampled.insert(1, 9);
    let canonical = crate::assembler::ranking::canonical_kmer;
    assert!(!supported_snv_alternative(
        &seq,
        60,
        &[dna(19, 150)],
        &[10],
        &sampled,
        canonical
    ));
}
