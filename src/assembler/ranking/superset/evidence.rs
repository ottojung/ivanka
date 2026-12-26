use super::K;

/// Two read counts are comparable when the lower is at least a quarter of
/// the higher. This is the floor the SNV audit already applies
/// (`support * 4 >= prior`) before it treats an alternative as its own
/// haplotype rather than its neighbour's noise.
const QUARTER: usize = 4;

/// The candidate's walk support must be comparable to that of the kept
/// contigs it would replace. It contains their whole path, so a true
/// longer walk of the same haplotype was built from about as many reads;
/// it ranks lower only on support per base. A walk with under a quarter of
/// their reads is a thin side path (a minority strain, a contaminant)
/// that merely shares their body, whatever its ends look like.
pub(super) fn comparable(support: usize, prior: usize) -> bool {
    support.saturating_mul(QUARTER) >= prior
}

/// The new end must be read-supported like the body it extends. `depth`
/// gives the read evidence of one 31-mer window, and the medians of three
/// parts of the candidate's profile are compared, so a few repeat windows
/// counted from both copies cannot carry an unsupported run:
/// - the body: the windows outside the run, all already kept;
/// - the run as a whole: a contaminant or error flank sits far below the
///   body, and so does a later-ranked minority strain under about a
///   quarter of the body's strain, which "new" alone cannot exclude;
/// - the K-1 windows of the run next to the body, each spanning the join:
///   a chimeric join has no reads across it even when both sides do.
///
/// The run and the join must each reach a quarter of the body, the same
/// comparability floor as walk support. One haplotype's depth stays within
/// that factor along its length, outside the read-length taper at a
/// molecule's very end, which a run of `MIN_NEW` or more mostly clears. No
/// read evidence at all (a body median of 0) never vouches for a swap.
pub(super) fn supported(
    seq: &[u8],
    (first, last): (usize, usize),
    depth: &dyn Fn(&[u8]) -> u32,
) -> bool {
    let profile: Vec<u32> = seq.windows(K).map(depth).collect();
    let run = &profile[first..=last];
    let (body, join) = if first == 0 {
        (
            &profile[last + 1..],
            &run[run.len().saturating_sub(K - 1)..],
        )
    } else {
        (&profile[..first], &run[..run.len().min(K - 1)])
    };
    let body = median(body) as usize;
    let reaches = |part: &[u32]| median(part) as usize * QUARTER >= body;
    body > 0 && reaches(run) && reaches(join)
}

fn median(depth: &[u32]) -> u32 {
    let mut depth = depth.to_vec();
    if depth.is_empty() {
        return 0;
    }
    let mid = depth.len() / 2;
    *depth.select_nth_unstable(mid).1
}
