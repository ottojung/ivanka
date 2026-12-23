//! How far original reads extend past a junction and what they match.
use super::Reads;
const MIN_COMPARE: usize = 32;
const WINDOW: usize = 50;
const MIN_MATCH_PERCENT: usize = 90;

/// `Some(true)` when some read continuation matches the claimed prefix at
/// >= 90%, `Some(false)` when reads testify but none does, `None` when no
/// read extends far enough to say anything.
///
/// `query` is the reverse complement of the middle just right of the
/// junction; `expected` is the reverse complement of the claimed prefix.
/// Both are in read orientation, so a read extension starts at the junction.
pub(super) fn support(query: &[u8], expected: &[u8], reads: &Reads) -> Option<bool> {
    let (tails, _) = reads.overhangs_with_ids(query);
    let mut verdict = None;
    for tail in tails {
        if tail.len() < MIN_COMPARE {
            continue;
        }
        let compared = WINDOW.min(tail.len());
        let matches = (0..compared).filter(|&i| tail[i] == expected[i]).count();
        let agrees = matches * 100 >= compared * MIN_MATCH_PERCENT;
        verdict = Some(verdict.unwrap_or(false) || agrees);
    }
    verdict
}
