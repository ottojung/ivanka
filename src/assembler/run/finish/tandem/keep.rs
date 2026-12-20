//! Redundancy and size checks on the pieces of a detected tandem.
use super::{rolling_canonical_kmers, FastMap};

/// A kept copy this much shorter than its sibling is not a genome copy.
const MIN_COPY_SHARE: usize = 2;

pub(super) type Record = (String, Vec<u8>, bool);

pub(super) fn short(pieces: &[(String, Vec<u8>)]) -> bool {
    let (a, b) = (pieces[0].1.len(), pieces[1].1.len());
    a.min(b) * MIN_COPY_SHARE < a.max(b)
}

fn covers(known: &FastMap<u64, ()>, seq: &[u8]) -> bool {
    let words: Vec<u64> = rolling_canonical_kmers(seq).collect();
    let shared = words.iter().filter(|k| known.contains_key(k)).count();
    !words.is_empty() && shared * 20 >= words.len() * 19
}

/// Redundancy of each piece against `known` and, for the second, the first.
pub(super) fn both_kept(known: &FastMap<u64, ()>, pieces: &[(String, Vec<u8>)]) -> bool {
    if covers(known, &pieces[0].1) {
        return false;
    }
    let mut with_first = known.clone();
    with_first.extend(rolling_canonical_kmers(&pieces[0].1).map(|k| (k, ())));
    !covers(&with_first, &pieces[1].1)
}

pub(super) fn keep(known: &mut FastMap<u64, ()>, pieces: [(String, Vec<u8>); 2]) -> Vec<Record> {
    let mut kept = Vec::new();
    for (id, seq) in pieces {
        if covers(known, &seq) {
            eprintln!("IVANKA_TANDEM_DROP {id} repeats another contig");
            continue;
        }
        known.extend(rolling_canonical_kmers(&seq).map(|k| (k, ())));
        kept.push((id, seq, true));
    }
    kept
}
