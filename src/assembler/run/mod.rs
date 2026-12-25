mod finish;
mod native_fragments;
pub(crate) use native_fragments::enable_phase_split;
mod prepare;
mod read_backed;
mod seed_duplicates;
mod seeds;
mod write_results;
use super::extension::extend;
use super::ranking::{canonical_kmer, select_supported_contigs_with_kmers};
use super::reads::{
    encode, fasta_seeds, rc, rolling_canonical_kmers, rolling_codes, FastMap, KmerCounts, Reads, K,
};
use super::run_seed::{append_preserving_diversity, assemble_candidates, rescue_short};
use super::setup::{balanced_seed_candidates, parse, write_fasta, write_snv_audit, Config};
use std::{io, time::Instant};

pub(crate) fn run() -> Result<(), Box<dyn std::error::Error>> {
    let config = parse().map_err(io::Error::other)?;
    let now = Instant::now();
    let prepared = prepare::assemble(&config)?;
    let residual = super::run_seed::residual::extend(
        &prepared.reads,
        &prepared.contigs,
        &prepared.support,
        super::run_seed::residual::DEFAULT_ROUNDS,
    )
    .map_err(io::Error::other)?;
    let standard = config.max_pairs.is_none()
        && config.max_contigs == 16
        && config.seeds.is_none()
        && config.audit.is_none();
    let written = finish::write(
        &config.output,
        config.max_contigs,
        config.audit.as_deref(),
        standard,
        prepared,
        residual,
        config.seeds.as_deref(),
    )?;
    eprintln!(
        "Ivanka wrote {} contigs in {:.1}s",
        written,
        now.elapsed().as_secs_f64()
    );
    Ok(())
}
