use super::propose::rank;
use super::propose::Proposal;
use super::tally::tally;
use super::{encode, K};
use std::collections::HashMap;

/// Every observed right start, in both orientations: its first K-mer maps to
/// the contig index and whether the read carries the reverse complement.
fn starts(records: &[(String, Vec<u8>)], left: usize) -> HashMap<u64, Vec<(usize, bool)>> {
    let mut starts: HashMap<u64, Vec<(usize, bool)>> = HashMap::new();
    for (right, (_, other)) in records.iter().enumerate() {
        if left == right || other.len() < K {
            continue;
        }
        if let Some(key) = encode(&other[..K]) {
            starts.entry(key).or_default().push((right, false));
        }
        if let Some(key) = encode(&super::rc(&other[..K])) {
            starts.entry(key).or_default().push((right, true));
        }
    }
    starts
}

/// Collect every bridge observed by at least `MIN_SUPPORT` distinct reads.
///
/// `overhangs` returns, for one contig, the read suffixes that extend its
/// right end exactly, paired with a distinct original-read id.
pub(super) fn proposals(
    records: &[(String, Vec<u8>)],
    max_gap: usize,
    overhangs: impl Fn(&[u8]) -> Vec<(Vec<u8>, u32)>,
) -> Vec<Proposal> {
    let mut out = Vec::new();
    for (left, (_, sequence)) in records.iter().enumerate() {
        if sequence.len() < K {
            continue;
        }
        let suffixes = overhangs(sequence);
        if suffixes.is_empty() {
            continue;
        }
        out.extend(tally(left, &suffixes, &starts(records, left), max_gap));
    }
    rank(out)
}
