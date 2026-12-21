use super::keep::represented;
use super::{decode, extend_forked, HashSet, Reads};

/// Independently examine the highest-depth seeds within the rescue budget.
/// Repeated seed identities are skipped; contigs are not consumed or merged.
pub(super) fn assemble_deep(
    reads: &Reads,
    contigs: &mut Vec<Vec<u8>>,
    supporting_counts: &mut Vec<usize>,
    rescue_limit: usize,
    attempted_seeds: &HashSet<u64>,
) {
    let mut deep = reads
        .seed_counts
        .iter()
        .filter(|(_, count)| **count >= 15)
        .map(|(&seed, &count)| (seed, count))
        .collect::<Vec<_>>();
    deep.sort_unstable_by(|a, b| b.1.cmp(&a.1).then_with(|| a.0.cmp(&b.0)));
    let mut rescued = 0usize;
    for (seed, count) in deep.into_iter().take(rescue_limit) {
        // Re-running deterministic extension on an identical anchor adds no contig.
        if attempted_seeds.contains(&seed) {
            continue;
        }
        // An anchor inside an accepted contig re-walks represented sequence.
        if represented(contigs, seed) {
            continue;
        }
        let done = extend_forked(decode(seed), &reads, 4, 1);
        let (seq, support) = (done.seq, done.support);
        if seq.is_empty() {
            continue;
        }
        if !contigs
            .iter()
            .any(|c| c.windows(seq.len()).any(|w| w == seq))
        {
            contigs.push(seq);
            supporting_counts.push(support);
            rescued += 1;
            if rescued.is_multiple_of(20) {
                eprintln!("high-depth rescue considered seed support {}", count);
            }
        }
    }
    eprintln!(
        "Ivanka supplementary high-depth seeds produced {} novel contigs",
        rescued
    );
}
