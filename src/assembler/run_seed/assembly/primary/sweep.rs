use super::{contained, progress, walk, Reads, State};

/// Primary pass: walk every seed in depth order. A seed inside an accepted
/// contig is walked too: sharing a 31-mer does not make its walk a copy of
/// the contig (adapter tails and close mixtures lose sequence without it).
pub(super) fn sweep(
    candidates: Vec<(u64, u32)>,
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    primary_limit: usize,
    state: &mut State,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
) {
    for (seed, count) in candidates {
        if state.attempted >= primary_limit || count < reads.seed_counts.floor {
            break;
        }
        if let Some((seq, support)) = walk::walk(seed, count, reads, state, late_phase_variants) {
            if !contained(contigs, &seq) {
                contigs.push(seq);
                supporting_counts.push(support);
            }
        }
        progress(state.attempted, contigs.len());
    }
}
