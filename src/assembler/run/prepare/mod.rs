use super::{assemble_candidates, balanced_seed_candidates, rescue_short, seeds, Config, Reads};
use std::error::Error;
mod release;
use release::release_completed_extension;

/// The selected candidates still carry their original per-read extension
/// support; the protected prefix is kept separate from discovered contigs.
pub(super) struct Prepared {
    pub(super) reads: Reads,
    pub(super) contigs: Vec<Vec<u8>>,
    pub(super) support: Vec<usize>,
    pub(super) protected: usize,
    pub(super) rescue: Option<Vec<u8>>,
    pub(super) mas: bool,
}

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
    assemble_candidates(candidates, &reads, &mut contigs, &mut supporting_counts)?;
    release_completed_extension(&mut reads, config.audit.is_some());
    let rescue = rescue_short(
        &config.reads1,
        &config.reads2,
        &reads,
        config.max_pairs,
        &contigs,
    )?;
    eprintln!(
        "Ivanka ranking {} candidates by read-support density with span-favourite priority; {} supplied seeds protected",
        contigs.len(),
        protected_seed_count,
    );
    Ok(Prepared {
        reads,
        contigs,
        support: supporting_counts,
        protected: protected_seed_count,
        rescue,
        mas: config.mas_anchor,
    })
}
