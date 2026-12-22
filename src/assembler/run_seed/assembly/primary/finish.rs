use super::{alternative, late, variants};

/// Close the primary pass exactly as before: collect phase and late-fork
/// alternates, then append one clearly distinct alternative to the primary.
pub(super) fn finish(
    alternates: &[(Vec<u8>, usize)],
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    phase_variants: &mut Vec<Vec<u8>>,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
) {
    variants::collect(alternates, contigs, phase_variants);
    late::collect_late(contigs, phase_variants, late_phase_variants);
    if let Some((seq, support)) = contigs
        .iter()
        .max_by_key(|c| c.len())
        .and_then(|primary| alternative(alternates, primary))
    {
        contigs.push(seq);
        supporting_counts.push(support);
    }
}
