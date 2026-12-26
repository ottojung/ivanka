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

/// The first and last index of the candidate's new 31-mers, when they form
/// one dense run of at least `MIN_NEW` at exactly one of its ends, with a
/// body of kept 31-mers on the other side. "New" means absent from every
/// kept contig; a later-ranked strain is not kept yet, which is why the
/// read evidence (see `evidence`) has to vouch for the run as well.
pub(super) fn new_end(kmers: &[u64], sets: &[HashSet<u64>]) -> Option<(usize, usize)> {
    let new: Vec<usize> = (0..kmers.len())
        .filter(|&i| sets.iter().all(|set| !set.contains(&kmers[i])))
        .collect();
    let (&first, &last) = (new.first()?, new.last()?);
    let at_start = first == 0;
    let at_end = last + 1 == kmers.len();
    let dense = new.len() * 10 >= (last - first + 1) * DENSE_TENTHS;
    // The body must hold at least a junction's worth of kept 31-mers.
    let body = if at_start {
        kmers.len() - last - 1
    } else {
        first
    };
    (new.len() >= MIN_NEW && at_start != at_end && dense && body >= K).then_some((first, last))
}
