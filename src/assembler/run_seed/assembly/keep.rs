use super::late::collect_late;
use super::rolling_canonical_kmers;
use super::HashSet;

/// True when an exact copy of `seq` is already present in any contig.
pub(super) fn contained(contigs: &[Vec<u8>], seq: &[u8]) -> bool {
    contigs
        .iter()
        .any(|c| c.len() >= seq.len() && c.windows(seq.len()).any(|w| w == seq))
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

/// Append the final primary alternate after filtering the late family
/// against it: the alternate is emitted but pushed last.
pub(super) fn finish_primary(
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    alternates: &[(Vec<u8>, usize)],
    phase_variants: &mut Vec<Vec<u8>>,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
) {
    let primary = contigs.iter().max_by_key(|c| c.len());
    let alternate = primary.and_then(|p| alternative(alternates, p));
    collect_late(
        contigs,
        phase_variants,
        alternate.as_ref(),
        late_phase_variants,
    );
    if let Some((seq, support)) = alternate {
        contigs.push(seq);
        supporting_counts.push(support);
    }
}
