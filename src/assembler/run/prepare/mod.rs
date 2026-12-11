use super::{assemble_candidates, balanced_seed_candidates, rescue_short, seeds, Config, Reads};
use std::error::Error;
mod prepared;
mod release;
pub(super) use prepared::Prepared;
use release::release_completed_extension;

pub(super) fn assemble(config: &Config) -> Result<Prepared, Box<dyn Error>> {
    let mut reads = release::load(config)?;
    let candidates = balanced_seed_candidates(&reads.seed_counts);
    let mut contigs = Vec::<Vec<u8>>::new();
    let mut supporting_counts = Vec::<usize>::new();
    seeds::attach(
        config.seeds.as_deref(),
        &reads,
        config.max_contigs,
        &mut contigs,
        &mut supporting_counts,
    )?;
    let protected_seed_count = contigs.len();
    let (mut phase_variants, mut late_phase_variants) = (Vec::new(), Vec::new());
    assemble_candidates(
        candidates,
        &reads,
        &mut contigs,
        &mut supporting_counts,
        &mut phase_variants,
        &mut late_phase_variants,
    )?;
    release_completed_extension(&mut reads, config.audit.is_some());
    let rescue = rescue_short(
        &config.reads1,
        &config.reads2,
        &reads,
        config.max_pairs,
        &contigs,
    )?;
    release::report(contigs.len(), protected_seed_count);
    Ok(Prepared {
        reads,
        contigs,
        support: supporting_counts,
        protected: protected_seed_count,
        rescue,
        phase_variants,
        late_phase_variants,
        mas: config.mas_anchor,
    })
}
