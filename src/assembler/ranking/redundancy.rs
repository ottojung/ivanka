use super::{canonical_kmer, rolling_canonical_kmers, supported_snv_alternative, HashSet};

pub(super) fn overlap(seq: &[u8], retained: &[Vec<u8>]) -> (usize, usize, bool, bool) {
    let sets = retained
        .iter()
        .map(|c| rolling_canonical_kmers(c).collect::<HashSet<_>>())
        .collect::<Vec<_>>();
    let mut valid = 0usize;
    let mut per = vec![0usize; sets.len()];
    let mut union = 0usize;
    let mut unique = HashSet::new();
    for k in rolling_canonical_kmers(seq) {
        valid += 1;
        unique.insert(k);
        union += usize::from(sets.iter().any(|set| set.contains(&k)));
        for (i, set) in sets.iter().enumerate() {
            per[i] += usize::from(set.contains(&k));
        }
    }
    // Redundancy means near-identical to ONE retained contig. Several partial
    // contigs together are not equivalent to one assembled haplotype.
    // Use union coverage only for substantially repeated paths: internal
    // copies can inflate their ranking without adding sequence evidence.
    let shared = if (valid - unique.len()) * 100 >= valid * 5 {
        union
    } else {
        per.into_iter().max().unwrap_or(0)
    };
    // A short sequence nearly contained in a longer supported contig adds
    // little assembly coverage but can divert reads during MiCall remapping.
    // Use a less strict overlap threshold only for these short fragments;
    // equal-length alternatives retain the normal haplotype-diversity rule.
    let longest = retained.iter().map(Vec::len).max().unwrap_or(0);
    let short_shadow = seq.len() * 4 <= longest * 3 && shared * 20 >= valid * 17;
    let union_shadow = valid > 0 && union * 20 >= valid * 19;
    (valid, shared, short_shadow, union_shadow)
}

// A one-base difference is retained separately only with enough read evidence.
pub(super) fn is_supported_alternative(
    seq: &[u8],
    support: usize,
    retained: &[Vec<u8>],
    retained_support: &[usize],
    sampled: &super::HashMap<u64, u32>,
) -> bool {
    supported_snv_alternative(
        &seq,
        support,
        retained,
        retained_support,
        sampled,
        canonical_kmer,
    )
}

#[cfg(test)]
#[path = "redundancy_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "redundancy_boundary_tests.rs"]
mod boundary_tests;
