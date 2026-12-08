use super::{choose, rc, rolling_canonical_kmers, Reads};
use std::collections::{HashMap, HashSet};
mod bridge;
#[cfg(test)]
mod bridge_tests;
mod overlap;
mod rank;
mod scan;
pub(super) use super::rolling_canonical_kmers as rolling_kmers;

pub(super) fn eligible(
    contigs: &[Vec<u8>],
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
) -> Vec<(Vec<u8>, usize)> {
    eligible_for(candidates, reads, |seq| {
        contigs
            .iter()
            .any(|old| choose::containing(old, seq).is_some())
    })
    .into_iter()
    .filter(|(seq, _)| bridged(&reads.seqs, contigs, seq))
    .collect()
}
#[rustfmt::skip]
fn bridged(seqs: &[Vec<u8>], contigs: &[Vec<u8>], seq: &[u8]) -> bool {
    let mut saw = false;
    for old in contigs {
        let Some(oriented) = choose::containing(old, seq) else { continue };
        saw = true;
        let Some(pos) = oriented.windows(old.len()).position(|w| w == old) else { continue };
        let (l, rj) = (pos == 0 || bridge::junction_ok(seqs, &oriented, pos), pos + old.len());
        if l && (rj >= oriented.len() || bridge::junction_ok(seqs, &oriented, rj)) { return true; }
    }
    !saw
}
#[rustfmt::skip]
pub(in super::super) fn eligible_for(candidates: &[(Vec<u8>, usize)], reads: &Reads, accept: impl Fn(&[u8]) -> bool) -> Vec<(Vec<u8>, usize)> {
    let (mut wanted, mut counts) = (HashSet::new(), HashMap::new());
    for (seq, _) in candidates {
        if seq.len() < 31 || seq.iter().any(|b| !b"ACGT".contains(b)) || !accept(seq) { continue; }
        let keys: HashSet<_> = rolling_canonical_kmers(seq).collect();
        if keys.len() != seq.len() - 30 { continue; }
        wanted.insert(overlap::canonical(seq));
        for k in keys { counts.insert(k, 0usize); }
    }
    if wanted.is_empty() { return Vec::new(); }
    let (total, witnessed) = scan::collect(reads, &wanted, &mut counts);
    rank::eligible(candidates, &witnessed, &counts, total)
}
