use super::{choose, rc, rolling_canonical_kmers, Reads};
mod anchor;
mod identity;
mod locus;
mod mas;
mod overlap;
mod prepare;
mod rank;
mod records;
mod scan;
pub(super) use mas::Mas;
pub(super) use scan::eligible;

/// MAS-gated entry for paths that must not bypass anchor counting.
/// Uses the same distinct-locus eligibility as `eligible` with the default
/// floor; callers pass their current contigs so the anchor locus rule and
/// the complete-join pairing-coherence witness apply identically.
pub(in super::super) fn eligible_mas(
    contigs: &[Vec<u8>],
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
) -> Vec<(Vec<u8>, usize)> {
    eligible(contigs, candidates, reads, Some(Mas::default()))
}

/// Recycle entry shared by the default and MAS paths. Default-off keeps
/// the established record-counting `eligible_for`; MAS uses `eligible_mas`
/// so `apply` cannot reintroduce a refused one-locus candidate.
pub(in super::super) fn eligible_recycle(
    contigs: &[Vec<u8>],
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
    mas: bool,
) -> Vec<(Vec<u8>, usize)> {
    if mas {
        eligible_mas(contigs, candidates, reads)
    } else {
        eligible_for(candidates, reads, |_| true)
    }
}

/// The same witness and local-support contract applies to all refill choices.
pub(in super::super) fn eligible_for(
    candidates: &[(Vec<u8>, usize)],
    reads: &Reads,
    accept: impl Fn(&[u8]) -> bool,
) -> Vec<(Vec<u8>, usize)> {
    let (wanted, mut counts) = prepare::collect(candidates, accept);
    if wanted.is_empty() {
        return Vec::new();
    }
    let (total, witnessed) = scan::collect(reads, None, &wanted, &mut counts);
    rank::eligible(candidates, &witnessed, &counts, total)
}
