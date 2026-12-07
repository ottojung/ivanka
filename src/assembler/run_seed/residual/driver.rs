use super::explained::Filter;
use super::merge::novel;
use super::order::{explaining, ranked};
use super::pairs::residual;
use super::Reads;

/// The loop is generic over one assembly round so stopping rules can be
/// tested without a full assembler run.
///
/// Support units: each count is the number of distinct reads from the read
/// set that produced its contig. Counts for appended residual contigs are
/// therefore in residual-read units, not original-read units. `ranked` runs
/// once over the original contigs before any residual contig exists, and
/// `order` only indexes those originals, so the mixed units never influence
/// peeling order or selection.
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
        let next = Reads::from_indexed_seqs(kept);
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
