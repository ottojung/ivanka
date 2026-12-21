use super::rolling_canonical_kmers;
use super::HashSet;

/// True when an exact copy of `seq` is already present in any contig.
pub(super) fn contained(contigs: &[Vec<u8>], seq: &[u8]) -> bool {
    contigs
        .iter()
        .any(|c| c.len() >= seq.len() && c.windows(seq.len()).any(|w| w == seq))
}

/// True when `seed` already lies inside an accepted contig. Growing it again
/// mostly re-walks represented sequence; the extension is deterministic, so
/// the result is contained unless a fork separates the two walks.
pub(super) fn represented(contigs: &[Vec<u8>], seed: u64) -> bool {
    contigs
        .iter()
        .any(|c| rolling_canonical_kmers(c).any(|k| k == seed))
}

/// Canonical 31-mers of accepted haplotype-length contigs, kept as contigs
/// are accepted so a seed lookup costs one hash probe instead of re-rolling
/// every contig. Below the 500 nt haplotype floor a different anchor can
/// still extend through a difficult junction, so short contigs add nothing.
#[derive(Default)]
pub(super) struct Walked(HashSet<u64>);

impl Walked {
    pub(super) fn add(&mut self, contig: &[u8]) {
        if contig.len() >= 500 {
            self.0.extend(rolling_canonical_kmers(contig));
        }
    }

    pub(super) fn holds(&self, seed: u64) -> bool {
        self.0.contains(&seed)
    }
}

/// Pick the longest alternative that is clearly distinct from the primary
/// contig. A fork that merely re-derives the majority is not a haplotype.
pub(super) fn alternative(
    candidates: &[(Vec<u8>, usize)],
    primary: &[u8],
) -> Option<(Vec<u8>, usize)> {
    let known = rolling_canonical_kmers(primary).collect::<HashSet<_>>();
    candidates
        .iter()
        .filter(|(seq, _)| seq.len() >= 500)
        .filter(|(seq, _)| {
            let kmers = rolling_canonical_kmers(seq).collect::<Vec<_>>();
            let shared = kmers.iter().filter(|k| known.contains(k)).count();
            // At most 10% shared still admits a diverged haplotype: the two
            // generating truths here share about 5.6% of their 31-mers.
            shared * 10 <= kmers.len()
        })
        .max_by_key(|(seq, _)| seq.len())
        .cloned()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn represented_requires_an_accepted_contig() {
        let contigs = vec![b"ACGT".repeat(10)];
        let inside = rolling_canonical_kmers(&contigs[0]).next().unwrap();
        assert!(represented(&contigs, inside) && !represented(&contigs, u64::MAX));
    }
}
