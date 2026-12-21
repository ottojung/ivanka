use super::{decode, extend, extend_forked, rolling_canonical_kmers, HashSet, Reads};
mod deep;
mod experiment_budget;
mod keep;
mod late;
#[cfg(feature = "late-fork-append-experiment")]
mod late_select;
#[cfg(all(test, feature = "late-fork-append-experiment"))]
mod late_tests;
mod primary;
mod variants;

fn progress(attempted: usize, accepted: usize) {
    if attempted.is_multiple_of(20) {
        eprintln!("tried {} seeds, accepted {}", attempted, accepted);
    }
}

/// Seeds inside an accepted haplotype-length contig need no second walk.
/// Below the 500 nt haplotype floor a different anchor can still extend
/// through a difficult junction, so short contigs stay eligible.
fn skip_represented(contigs: &[Vec<u8>], seed: u64) -> bool {
    cfg!(feature = "primary-represented-seed-skip")
        && contigs
            .iter()
            .any(|c| c.len() >= 500 && rolling_canonical_kmers(c).any(|k| k == seed))
}

pub(crate) fn assemble_candidates(
    candidates: Vec<(u64, u32)>,
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    phase_variants: &mut Vec<Vec<u8>>,
    late_phase_variants: &mut Vec<(Vec<u8>, usize)>,
) -> Result<(), String> {
    let (primary_limit, rescue_limit) = experiment_budget::limits()?;
    let attempted_seeds = primary::assemble_primary(
        candidates,
        reads,
        contigs,
        supporting_counts,
        primary_limit,
        phase_variants,
        late_phase_variants,
    );
    deep::assemble_deep(
        reads,
        contigs,
        supporting_counts,
        rescue_limit,
        &attempted_seeds,
    );
    Ok(())
}
