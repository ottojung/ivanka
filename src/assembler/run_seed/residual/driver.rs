use super::explained::Filter;
use super::merge::novel;
use super::order::{explaining, ranked};
use super::pairs::residual;
use super::Reads;

/// The loop is generic over one assembly round so stopping rules can be
/// tested without a full assembler run.
///
/// Support units: each count is the number of distinct reads from the read
/// set that produced its contig, so appended residual contigs carry
/// residual-read units. They stay inside this private working copy: `ranked`
/// runs once over the original contigs, `order` only indexes those originals,
/// and the caller receives fresh sequences without their counts.
pub(super) fn extend_with(
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    support: &mut Vec<usize>,
    rounds: usize,
    mut assemble: impl FnMut(&Reads, &mut Vec<Vec<u8>>, &mut Vec<usize>) -> Result<(), String>,
) -> Result<usize, String> {
    let original = contigs.len();
    let order = ranked(contigs, support);
    let mut owned: Option<Reads> = None;
    let mut total = 0usize;
    for limit in 1..=rounds {
        if limit > original {
            break;
        }
        let current = owned.as_ref().unwrap_or(reads);
        let explaining = explaining(contigs, &order, limit);
        let filter = Filter::new(&explaining);
        let kept = residual(current, &filter);
        if kept.is_empty() || kept.len() == current.seqs.len() {
            break;
        }
        let mut next = Reads::from_indexed_seqs(kept);
        // Depth is the whole sample's: a residual is a deep mixture's minor strains.
        next.seed_counts.typical = reads.seed_counts.typical;
        let (mut fresh, mut fresh_support) = (Vec::new(), Vec::new());
        assemble(&next, &mut fresh, &mut fresh_support)?;
        let added = novel(reads, contigs, support, fresh, fresh_support);
        eprintln!(
            "IVANKA_RESIDUAL explained={} kept_pairs={} added={}",
            limit,
            next.seqs.len() / 4,
            added
        );
        total += added;
        owned = Some(next);
        if added == 0 {
            break;
        }
    }
    Ok(total)
}
