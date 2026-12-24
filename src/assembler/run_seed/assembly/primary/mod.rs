mod finish;
mod sweep;
mod walk;

use super::keep::{alternative, contained};
use super::{decode, extend_forked, late, produced, progress, variants, HashSet, Reads};

/// Bounded bookkeeping shared by the two primary passes.
#[derive(Default)]
struct State {
    attempted: usize,
    attempted_seeds: HashSet<u64>,
    alternates: Vec<(Vec<u8>, usize)>,
}

pub(super) fn assemble_primary(
    candidates: Vec<(u64, u32)>,
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    primary_limit: usize,
    phase_variants: &mut Vec<Vec<u8>>,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
) -> HashSet<u64> {
    let mut state = State::default();
    sweep::sweep(
        candidates,
        reads,
        contigs,
        supporting_counts,
        primary_limit,
        &mut state,
        late_phase_variants,
    );
    finish::finish(
        &state.alternates,
        contigs,
        supporting_counts,
        phase_variants,
        late_phase_variants,
    );
    std::mem::take(&mut state.attempted_seeds)
}
