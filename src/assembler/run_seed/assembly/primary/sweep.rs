use super::{contained, progress, walk, Reads, State};

/// First primary pass: walk unrepresented seeds in depth order and remember,
/// for every accepted contig, its best represented seed for one revisit.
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
        if state.walked.holds(seed) {
            let State {
                walked, pending, ..
            } = state;
            walked.defer(seed, count, pending);
            continue;
        }
        if let Some((seq, support)) = walk::walk(seed, count, reads, state, late_phase_variants) {
            if !contained(contigs, &seq) {
                state.walked.add(&seq, contigs.len());
                contigs.push(seq);
                supporting_counts.push(support);
                state.pending.push(None);
            }
        }
        progress(state.attempted, contigs.len());
    }
}
