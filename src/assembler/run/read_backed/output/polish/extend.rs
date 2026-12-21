use super::Reads;
use std::collections::HashSet;

const MIN_FRAGMENTS: usize = 2;
const MIN_RATIO: usize = 2;

pub(super) fn terminal(sequence: &[u8], reads: &Reads, max: usize) -> Vec<u8> {
    let hits = reads.cached_overhangs(sequence);
    let (suffixes, ids) = reads.overhang_view(&hits);
    consensus(&suffixes, &ids, max)
}

/// Extend while the leading base is shared by at least two distinct
/// fragments and outnumbers every alternative by `MIN_RATIO`.
fn consensus(suffixes: &[&[u8]], ids: &[u32], max: usize) -> Vec<u8> {
    let bases = [b'A', b'C', b'G', b'T'];
    let mut seen = HashSet::new();
    let mut remaining: Vec<&[u8]> = suffixes
        .iter()
        .zip(ids)
        .filter(|(_, id)| seen.insert(**id))
        .map(|(suffix, _)| *suffix)
        .collect();
    let mut out = Vec::new();
    for i in 0..max {
        let mut counts = [0usize; 4];
        for suffix in &remaining {
            if let Some(j) = suffix
                .get(i)
                .and_then(|base| bases.iter().position(|x| x == base))
            {
                counts[j] += 1;
            }
        }
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        if sorted[0] < MIN_FRAGMENTS || sorted[0] < MIN_RATIO * sorted[1] {
            break;
        }
        let rank = counts.iter().position(|n| *n == sorted[0]).unwrap();
        let base = bases[rank];
        out.push(base);
        remaining.retain(|suffix| suffix.get(i) == Some(&base));
    }
    out
}
