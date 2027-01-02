mod build;
mod code_hash;
mod scan;
#[cfg(test)]
mod tests;
mod votes;

use super::map::{Index, Pair, MAX_GAP, MIN_ANCHOR};
use super::split;
use super::{rolling_canonical_kmers, Reads};

/// Bound on combined contig k-mers per read scan. A performance bound only:
/// grouping cannot change any contig's mapped pairs.
const GROUP_KMERS: usize = 240_000;

/// Judge every contig after `protected` once, when `limit` admits a split.
/// Contigs left unjudged by the caller carry `None`.
pub(super) fn judged(
    contigs: &[Vec<u8>],
    protected: usize,
    limit: usize,
    reads: &Reads,
) -> Vec<Option<Vec<Vec<u8>>>> {
    let mut judged: Vec<Option<Vec<Vec<u8>>>> = vec![None; contigs.len()];
    if limit > 0 && protected < contigs.len() {
        let seqs: Vec<&[u8]> = contigs[protected..].iter().map(Vec::as_slice).collect();
        for (offset, pcs) in split::pieces(&seqs, reads).into_iter().enumerate() {
            judged[protected + offset] = Some(pcs);
        }
    }
    judged
}

/// Map reads once per group of contigs. For every contig the result equals
/// `pairs::mapped`: the same spanning pairs in the same order.
pub(super) fn mapped_many<'a>(seqs: &[&[u8]], reads: &'a Reads) -> Vec<Vec<Pair<'a>>> {
    let mut out = Vec::with_capacity(seqs.len());
    let mut start = 0;
    while start < seqs.len() {
        let mut end = start + 1;
        let mut total = seqs[start].len();
        while end < seqs.len() && total + seqs[end].len() <= GROUP_KMERS {
            total += seqs[end].len();
            end += 1;
        }
        let combined = build::Combined::new(&seqs[start..end]);
        out.extend(scan::mapped(&combined, &seqs[start..end], reads));
        start = end;
    }
    out
}
