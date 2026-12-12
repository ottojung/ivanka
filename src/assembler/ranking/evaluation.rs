use super::redundancy;
use super::HashMap;

// Read-support classification must never depend on alignment references.
// A supported Hamming-1 neighbour near a contig end has no unphased audit row:
// the audit needs a full 31-mer context on both sides of the substitution, yet
// the 95% overlap rule would suppress the neighbour. Keep it in the ordinary
// FASTA rather than losing an abundant haplotype silently; low-support,
// low-relative-abundance and short-fragment noise stays suppressible under
// the audit's own floors (length >= 128, support >= 50).
pub(super) fn keep_unauditable_haplotype(
    seq: &[u8],
    support: usize,
    snv: bool,
    retained: &[Vec<u8>],
    retained_support: &[usize],
    sampled: &HashMap<u64, u32>,
) -> bool {
    seq.len() >= 128
        && !sampled.is_empty()
        && support >= 50
        && !snv
        && retained
            .iter()
            .zip(retained_support)
            .any(|(prior, &prior_support)| {
                support.saturating_mul(4) >= prior_support
                    && prior.len() == seq.len()
                    && prior.iter().zip(seq).filter(|(a, b)| a != b).count() == 1
            })
}

pub(super) fn evaluate(
    seq: &[u8],
    support: usize,
    retained: &[Vec<u8>],
    retained_support: &[usize],
    sampled: &HashMap<u64, u32>,
) -> (usize, usize, bool, bool, bool, bool) {
    let (valid, shared, short_shadow, union_shadow) = redundancy::overlap(seq, retained);
    let snv =
        redundancy::is_supported_alternative(seq, support, retained, retained_support, sampled);
    let unauditable =
        keep_unauditable_haplotype(seq, support, snv, retained, retained_support, sampled);
    #[cfg(feature = "reach-funnel-diagnostic")]
    super::reach::note(
        seq,
        support,
        retained,
        retained_support,
        sampled,
        snv,
        unauditable,
    );
    (valid, shared, short_shadow, snv, unauditable, union_shadow)
}
