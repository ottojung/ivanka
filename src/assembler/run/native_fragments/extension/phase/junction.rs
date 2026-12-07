use super::alleles::Alleles;
use super::pairs::{sides, ALT, MATCH};
use super::{rolling_canonical_kmers, Reads};
use std::collections::{HashMap, HashSet};

const WINDOW: usize = 500;
const MIN_INFORMATIVE: usize = 5;
const MAX_DISCORDANT_PCT: usize = 25;

fn identity<'a>(a: &'a [u8], b: &'a [u8]) -> &'a [u8] {
    a.min(b)
}

/// Veto only a well-supported junction whose spanning pairs disagree on the
/// haplotype they connect: one side matches the contig, the other carries an
/// alternative allele. A junction with too few spanning pairs is not judged.
pub(super) fn ok(reads: &Reads, seq: &[u8], j: usize) -> bool {
    let left = rolling_canonical_kmers(&seq[j.saturating_sub(WINDOW)..j]).collect::<HashSet<_>>();
    let right =
        rolling_canonical_kmers(&seq[j..(j + WINDOW).min(seq.len())]).collect::<HashSet<_>>();
    if left.is_empty() || right.is_empty() {
        return true;
    }
    let alleles = Alleles::new(&left, &right);
    let mut seen = HashSet::new();
    let mut memo = HashMap::new();
    let mut counts = [0usize; 2];
    for pair in reads.seqs.chunks_exact(4) {
        let a = identity(&pair[0], &pair[1]);
        let b = identity(&pair[2], &pair[3]);
        if !seen.insert((a.min(b), a.max(b))) {
            continue;
        }
        let (l, r) = sides(&pair[0], &pair[2], &alleles, &mut memo);
        if (l & MATCH != 0 && r & ALT != 0) || (l & ALT != 0 && r & MATCH != 0) {
            counts[1] += 1;
        } else if l != 0 && r != 0 {
            counts[0] += 1;
        }
    }
    let total = counts[0] + counts[1];
    total < MIN_INFORMATIVE || counts[1] * 100 <= MAX_DISCORDANT_PCT * total
}
