use super::{decode, extend_forked, produced, Reads, State};

/// One bounded primary walk. Counts the attempt, remembers the seed and
/// returns the extension when it produced sequence.
pub(super) fn walk(
    seed: u64,
    count: u32,
    reads: &Reads,
    state: &mut State,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
) -> Option<(Vec<u8>, usize)> {
    state.attempted += 1;
    state.attempted_seeds.insert(seed);
    let grown = extend_forked(decode(seed), reads, 4, 1);
    state.alternates.extend(grown.alternate);
    late_phase_variants.extend(grown.late_alternates);
    if grown.seq.is_empty() {
        return None;
    }
    produced(state.attempted, count, grown.seq.len());
    Some((grown.seq, grown.support))
}
