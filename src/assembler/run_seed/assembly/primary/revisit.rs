use super::{contained, distinct_length, progress, walk, Reads, State};

/// One bounded revisit per accepted contig, in acceptance order and only
/// while the budget lasts. A represented seed can still anchor a distinct
/// haplotype when the accepted contig is a mosaic. Only genuinely novel,
/// full-length output is accepted, so a single haplotype pays at most one
/// extra walk per contig and a truncated re-walk is never taken for one.
pub(super) fn revisit(
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    state: &mut State,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
    primary_limit: usize,
) {
    let pending = std::mem::take(&mut state.pending);
    for (owner, entry) in pending.into_iter().enumerate() {
        let Some((seed, count)) = entry else {
            continue;
        };
        if state.attempted >= primary_limit {
            break;
        }
        let owner_len = contigs[owner].len();
        let grown = walk::walk(seed, count, reads, state, late_phase_variants);
        if let Some((seq, support)) = grown {
            if !contained(contigs, &seq)
                && !state.walked.near_copy(&seq)
                && distinct_length(owner_len, seq.len())
            {
                state.walked.add(&seq, contigs.len());
                contigs.push(seq);
                supporting_counts.push(support);
            }
        }
        progress(state.attempted, contigs.len());
    }
}
