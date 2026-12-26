use super::evidence::{median, QUARTER};
use super::span::spans;
use super::ReadHits;
use std::ops::Range;

/// Least reads that must cross each edge, however thin the body: one or
/// two could be a single chimeric molecule or its PCR copies.
const MIN_READS: u32 = 3;

/// Most indexed hits one check places. Each placement is a re-alignment
/// of a read, so a deep sample (~9,000x) would cost about one pass over
/// all its reads per candidate (~0.25 s). Above this, only reads whose
/// hashed id is a multiple of hits / `BUDGET` (rounded up) are placed: a
/// uniform sample, so the body's and each edge's counts shrink alike and
/// the quarter test keeps its meaning. 400,000 hits are ~30,000 reads of
/// 150 bases, ~100 crossing each point of a 9-kb contig, far above
/// `MIN_READS`, which then stands for `MIN_READS` x stride reads.
const BUDGET: usize = 400_000;

/// Whether enough reads cross every point of `edges` (see `run::Run`): at
/// least `MIN_READS`, and a quarter of the median count of reads crossing
/// the body's points `body` by the same margin. `hits` is the candidate's
/// total of indexed hits, which sets the sample. Single reads are used:
/// the index keeps no mate pairing or insert size.
pub(super) fn crossed(
    seq: &[u8],
    edges: &[usize],
    body: Range<usize>,
    hits: usize,
    reads: &dyn ReadHits,
) -> bool {
    let stride = hits.div_ceil(BUDGET).max(1) as u64;
    let (spans, placed) = spans(seq, stride, reads);
    let median = median(&spans[body]);
    let weakest = edges.iter().map(|&e| spans[e]).min().unwrap_or(0);
    let pass = weakest >= MIN_READS && weakest as usize * QUARTER >= median as usize;
    eprintln!(
        "IVANKA_SELECTION_SPAN length={} edges={} stride={stride} placed={placed} body={median} weakest={weakest} pass={pass}",
        seq.len(),
        edges.len()
    );
    pass
}
