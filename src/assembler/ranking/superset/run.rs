use super::{HashSet, K};

/// Least new 31-mers the end run must add. Three substitutions spaced a
/// k-mer apart near a contig tip make at most 3K = 93 new 31-mers, so a
/// run longer than that is sequence, not a cluster of tip errors; 100
/// rounds 3K up. Together with the redundancy rule (under 5% new) it
/// limits the swap to ends of 100 bases up to about a twentieth of the
/// contig, such as the ~550-base HIV 5' leader before the first R repeat.
pub(super) const MIN_NEW: usize = 100;

/// Share of the end run's span that must be new, as tenths. A real end
/// may reuse a few kept 31-mers (a short terminal repeat such as HIV's
/// 43-base R holds 13), but no more than one in ten: new 31-mers spread
/// along the candidate are another strain's variants, not a lost end.
const DENSE_TENTHS: usize = 9;

/// The candidate's new 31-mers: `first` and `last` index of the run, and
/// `edges`, every point (before a base) where a new and a kept 31-mer
/// meet. That is the join to the body and, when the run reuses a few kept
/// 31-mers, both sides of each such stretch: extension can join two
/// molecules at any of them, so read evidence must vouch for each.
pub(super) struct Run {
    pub(super) first: usize,
    pub(super) last: usize,
    pub(super) edges: Vec<usize>,
}

/// The run, when the new 31-mers form one dense run of at least `MIN_NEW`
/// at exactly one of the candidate's ends, with a body of kept 31-mers on
/// the other side. "New" means absent from every kept contig; a
/// later-ranked strain is not kept yet, which is why the read evidence
/// (see `evidence`) has to vouch for the run as well.
pub(super) fn new_end(kmers: &[u64], sets: &[HashSet<u64>]) -> Option<Run> {
    let is_new: Vec<bool> = kmers
        .iter()
        .map(|kmer| sets.iter().all(|set| !set.contains(kmer)))
        .collect();
    let count = is_new.iter().filter(|&&n| n).count();
    let first = is_new.iter().position(|&n| n)?;
    let last = is_new.iter().rposition(|&n| n)?;
    let at_start = first == 0;
    let at_end = last + 1 == kmers.len();
    let dense = count * 10 >= (last - first + 1) * DENSE_TENTHS;
    // The body must hold at least a junction's worth of kept 31-mers.
    let body = if at_start {
        kmers.len() - last - 1
    } else {
        first
    };
    // New 31-mer i - 1, kept i: before the kept one's first base, i. Kept
    // i - 1, new i: before the new one's last base, the first not kept.
    let edges = (1..kmers.len())
        .filter(|&i| is_new[i - 1] != is_new[i])
        .map(|i| if is_new[i - 1] { i } else { i - 1 + K })
        .collect();
    let run = Run { first, last, edges };
    (count >= MIN_NEW && at_start != at_end && dense && body >= K).then_some(run)
}
