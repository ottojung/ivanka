//! Reclaim only output capacity already freed by exact caller-seed omission.
use super::{additive, extension, represent, support, Reads};
use std::collections::HashSet;
use std::io;

/// Existing output sequences and their order are unchanged. Each additional
/// fragment has a complete original observation and locally supported keys.
///
/// When `mas` is set, the same distinct-locus anchor eligibility used by
/// `extension::evidence::eligible` applies. A refill candidate is novel by
/// construction (disjoint from every current contig), so it contains no
/// contig end to anchor against and `eligible_mas` fail-closes to empty:
/// no seed-omission refill is admitted under `--mas-anchor`. This is an
/// explicit disposition, not a silent bypass: refill has no containing
/// contig to count distinct extending loci from, so anchor gating cannot
/// positively admit it. Default-off (`mas == false`) keeps the established
/// record-counting `eligible_for` path byte-identically.
pub(in super::super) fn verified(
    contigs: &mut Vec<Vec<u8>>,
    reads: &Reads,
    supplied: &str,
    omitted: usize,
    mas: bool,
) -> io::Result<()> {
    if omitted == 0 {
        return Ok(());
    }
    let limit = contigs.len().saturating_add(omitted);
    let mut covered = HashSet::new();
    represent::covered(&mut covered, contigs, Some(supplied))?;
    let ranked = support::ranked(reads);
    let eligible = if mas {
        extension::evidence::eligible_mas(contigs, &ranked, reads)
    } else {
        extension::evidence::eligible_for(&ranked, reads, |seq| {
            represent::novel_count(&covered, seq) > 0
        })
    };
    let added = additive::fill(contigs, &mut covered, &eligible, limit, reads);
    if mas {
        eprintln!("IVANKA_NATIVE_SEED_OMISSION_REFILL_MAS omitted={omitted} added={added}");
    } else {
        eprintln!("IVANKA_NATIVE_SEED_OMISSION_REFILL omitted={omitted} added={added}");
    }
    Ok(())
}

#[cfg(test)]
mod tests;
#[cfg(test)]
use super::{rc, reads, sequence};
