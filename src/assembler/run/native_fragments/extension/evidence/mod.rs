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
