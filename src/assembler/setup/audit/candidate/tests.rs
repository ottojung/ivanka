//! The SNV audit's limits at their exact values (output lock, beta.1 sample).
use super::{evidence::evidence, local_variants, FastMap};
use std::collections::HashSet;

const CANONICAL: fn(&[u8]) -> Option<u64> = crate::assembler::ranking::canonical_kmer;

fn parent() -> Vec<u8> {
    let mut x = 71u64;
    (0..300)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect()
}

/// The parent with one base changed at `pos`, and its words sampled 5 times.
fn variant(parent: &[u8], pos: usize, sampled: &mut FastMap<u64, u32>) -> Vec<u8> {
    let mut seq = parent.to_vec();
    seq[pos] = if parent[pos] == b'A' { b'C' } else { b'A' };
    sampled.extend(seq.windows(31).filter_map(CANONICAL).map(|k| (k, 5)));
    seq
}

#[test]
fn an_snv_needs_more_than_31_letters_on_its_right() {
    let (p, mut sampled) = (parent(), FastMap::default());
    let represented: HashSet<u64> = p.windows(31).filter_map(CANONICAL).collect();
    let at = |pos, s: &mut FastMap<u64, u32>| variant(&p, pos, s);
    let (near, nearer) = (at(268, &mut sampled), at(269, &mut sampled));
    assert!(evidence(&near, &p, &represented, &sampled, CANONICAL).is_some());
    assert!(evidence(&nearer, &p, &represented, &sampled, CANONICAL).is_none());
}

#[test]
fn the_audit_keeps_at_most_16_observations() {
    let (p, mut sampled) = (parent(), FastMap::default());
    let rejected: Vec<_> = (0..20)
        .map(|i| (variant(&p, 40 + 10 * i, &mut sampled), 9))
        .collect();
    assert_eq!(
        local_variants(&rejected, &[p], &sampled, CANONICAL).len(),
        16
    );
}
