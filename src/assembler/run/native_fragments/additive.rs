use super::{extension, represent, Reads};
use std::collections::HashSet;

/// Fill only the slots left by the unchanged baseline allocation.
///
/// Candidates stay intact: represented regions are neither trimmed nor
/// replaced. Ranking is by unique canonical 31-mer identities contributed,
/// then by distinct observed-pair support. Deterministic ranked order and a
/// strict improvement test keep ties stable. Phase filtering is refreshed
/// before every addition, because each added contig changes the spans a
/// later candidate would be judged against.
pub(super) fn fill(
    contigs: &mut Vec<Vec<u8>>,
    represented: &mut HashSet<u64>,
    candidates: &[(Vec<u8>, usize)],
    limit: usize,
    reads: &Reads,
) -> usize {
    let mut added = 0;
    while contigs.len() < limit {
        let phased = extension::phase::retain(contigs, candidates, reads);
        let mut best: Option<(usize, usize, usize)> = None;
        for (index, (seq, support)) in phased.iter().enumerate() {
            let novel = represent::novel_count(represented, seq);
            if novel == 0 {
                continue;
            }
            if best.is_none_or(|(n, s, _)| (novel, *support) > (n, s)) {
                best = Some((novel, *support, index));
            }
        }
        let Some((_, _, index)) = best else { break };
        let chosen = phased[index].0.clone();
        eprintln!(
            "IVANKA_NATIVE_FRAGMENT_ADDED_UNIQUE novel_kmers={} len={}",
            represent::novel_count(represented, &chosen),
            chosen.len()
        );
        represent::cover(represented, &chosen);
        contigs.push(chosen);
        added += 1;
    }
    added
}
