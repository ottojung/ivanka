use super::candidates::Candidate;
use super::kmers::{kmers, last_kmer};
use super::seq::index;
use super::types::Params;

/// Per-position majority over the extending suffixes, limited to reads
/// agreeing with every accepted base. Truncates before a repeated 31-mer,
/// the conservative defence against chimera joins between repeated loci.
pub(crate) fn consensus(seq: &[u8], candidates: &[Candidate], params: &Params) -> (Vec<u8>, bool) {
    let mut remaining = candidates
        .iter()
        .map(|c| c.suffix.as_slice())
        .collect::<Vec<_>>();
    let mut seen = kmers(seq);
    let mut tail = seq.to_vec();
    let mut out = Vec::new();
    for i in 0..params.max_step {
        let mut counts = [0usize; 4];
        for suffix in &remaining {
            if let Some(&base) = suffix.get(i) {
                if let Some(k) = index(base) {
                    counts[k] += 1;
                }
            }
        }
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        if sorted[0] < params.min_cover || sorted[0] < params.min_ratio.saturating_mul(sorted[1]) {
            break;
        }
        let base = b"ACGT"[counts.iter().position(|&n| n == sorted[0]).unwrap()];
        if let Some(key) = last_kmer(&tail, base) {
            if !seen.insert(key) {
                return (out, true);
            }
        }
        out.push(base);
        tail.push(base);
        remaining.retain(|suffix| suffix.get(i) == Some(&base));
    }
    (out, false)
}
