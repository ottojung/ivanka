mod additive;
#[cfg(test)]
mod cases;
mod extension;
mod rank;
mod recycle;
mod represent;
mod select;
mod support;
#[cfg(test)]
mod tests;

pub(super) use super::{fasta_seeds, rc, rolling_canonical_kmers, Reads};
pub(crate) use extension::phase::mapped_pairs;
#[cfg(feature = "residual-fragment-emission")]
pub(crate) use extension::residual;
pub(crate) use select::retain;

/// Split phase-discordant grown contigs, duplicating parent support counts
/// onto pieces. Unlike fragment recovery this is not seed-gated: long
/// main-cycle composites exist in unseeded runs too. Seeds stay protected.
pub(super) fn phase_split_counted(
    contigs: &mut Vec<Vec<u8>>,
    counts: &mut Vec<usize>,
    reads: &Reads,
    protected: usize,
) -> Vec<usize> {
    extension::phase::split_list(contigs, Some(counts), reads, protected, usize::MAX)
}

/// Bounded final-list variant: never exceeds the caller's contig limit.
/// Returns one parent index per piece for sibling retention downstream.
pub(super) fn phase_split(
    contigs: &mut Vec<Vec<u8>>,
    reads: &Reads,
    protected: usize,
    limit: usize,
) -> Vec<usize> {
    extension::phase::split_list(contigs, None, reads, protected, limit)
}

/// Preserve the existing seeded-only activation of native fragment recovery.
pub(super) fn retain_seeded(
    contigs: &mut Vec<Vec<u8>>,
    reads: &Reads,
    limit: usize,
    supplied: Option<&str>,
    protected: usize,
    mas: bool,
) -> std::io::Result<()> {
    if let Some(path) = supplied {
        retain(contigs, reads, limit, supplied, protected, mas)?;
        if contigs.len() == limit && !reads.seqs.is_empty() {
            let omitted = super::seed_duplicates::omitted(contigs, path)?;
            recycle::refill::verified(contigs, reads, path, omitted, mas)?;
        }
    }
    Ok(())
}
