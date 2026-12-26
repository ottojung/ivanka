use super::{span, ReadHits, K};

/// Two read counts are comparable when the lower is at least a quarter of
/// the higher. This is the floor the SNV audit already applies
/// (`support * 4 >= prior`) before it treats an alternative as its own
/// haplotype rather than its neighbour's noise.
pub(super) const QUARTER: usize = 4;

/// Least median indexed depth of the body for any swap. Only every twelfth
/// read window is indexed, so a window's depth is about its coverage over
/// 12: a median of 4 is already ~50 reads deep. Below 4, a quarter of the
/// body is under one indexed hit, so the quarter test passes on any single
/// hit and no longer tells a thin flank from the body; one read more or
/// less in a window then also moves the median by a quarter or more.
const FLOOR: usize = 4;

/// The candidate's walk support must be comparable to that of the kept
/// contigs it would replace. It contains their whole path, so a true
/// longer walk of the same haplotype was built from about as many reads;
/// it ranks lower only on support per base. A walk with under a quarter of
/// their reads is a thin side path (a minority strain, a contaminant)
/// that merely shares their body, whatever its ends look like.
pub(super) fn comparable(support: usize, prior: usize) -> bool {
    support.saturating_mul(QUARTER) >= prior
}

/// The new end must be read-supported like the body it extends. A window's
/// depth is its count of indexed read hits, and medians are compared, so a
/// few repeat windows counted from both copies cannot carry a thin run:
/// - the body (the windows outside the run, all already kept) must reach
///   `FLOOR`;
/// - the run as a whole must reach a quarter of the body: a contaminant or
///   error flank sits far below it, and so does a later-ranked minority
///   strain under about a quarter of the body's strain, which "new" alone
///   cannot exclude;
/// - reads must cross the join itself (see `span`): every 31-mer across a
///   chimeric join is in the reads, since extension made it from them.
///
/// Depth tapers over the last read length of a molecule, so a true end
/// whose run sits mostly in that taper can fail the run test; the swap is
/// then not made and the clipped copy stays, which is the old behaviour.
pub(super) fn supported(seq: &[u8], (first, last): (usize, usize), reads: &dyn ReadHits) -> bool {
    let profile: Vec<u32> = seq.windows(K).map(|w| reads.hits(w).len() as u32).collect();
    let run = median(&profile[first..=last]) as usize;
    let (body, join) = if first == 0 {
        (&profile[last + 1..], last + 1)
    } else {
        (&profile[..first], first + K - 1)
    };
    let body = median(body) as usize;
    body >= FLOOR && run * QUARTER >= body && span::crossed(seq, join, first == 0, reads)
}

pub(super) fn median(values: &[u32]) -> u32 {
    let mut values = values.to_vec();
    if values.is_empty() {
        return 0;
    }
    let mid = values.len() / 2;
    *values.select_nth_unstable(mid).1
}
