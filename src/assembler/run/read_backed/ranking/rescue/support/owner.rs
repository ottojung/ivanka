use super::rolling_canonical_kmers;
use std::collections::HashSet;

/// True when replacing the established path would drop a distinct sequence:
/// lost read pairs, or a contig whose 31-mers the pair does not explain.
pub(crate) fn lost_replacement(lost: usize, seqs: &[Vec<u8>], a: usize, b: usize) -> bool {
    cfg!(feature = "haplotype-owner-experiment")
        && a != 0
        && (lost > 0 || drops_distinct_sequence(seqs, a, b))
}

fn drops_distinct_sequence(seqs: &[Vec<u8>], a: usize, b: usize) -> bool {
    let kept: HashSet<u64> = [a, b]
        .iter()
        .flat_map(|&i| rolling_canonical_kmers(&seqs[i]))
        .collect();
    seqs.iter()
        .enumerate()
        .filter(|(i, _)| *i != a && *i != b)
        .any(|(_, seq)| {
            let kmers = rolling_canonical_kmers(seq).collect::<Vec<_>>();
            kmers.iter().filter(|k| kept.contains(k)).count() * 100 < kmers.len() * 98
        })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_dropping_a_distinct_sequence() {
        let seqs = vec![vec![b'A'; 1000], vec![b'A'; 990], vec![b'C'; 1000]];
        assert!(drops_distinct_sequence(&seqs, 0, 1));
        assert!(!drops_distinct_sequence(&seqs, 0, 2));
    }

    #[cfg(feature = "haplotype-owner-experiment")]
    #[test]
    fn rejects_a_lost_pair() {
        let seqs = vec![vec![b'A'; 1000], vec![b'C'; 1000]];
        assert!(lost_replacement(5, &seqs, 1, 0));
    }
}
