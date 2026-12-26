use super::evidence::{median, QUARTER};
use super::{HashSet, ReadHits, K};

/// Bases a read must match exactly on each side of the join to count as
/// crossing it. Extension joins reads that overlap exactly by K or more,
/// so a chimeric join through a shared stretch of K to 2K-1 bases has
/// every 31-mer across it in the reads, and reads that reach into the
/// other side by up to that stretch; none matches further. 2K asks each
/// counted read for a whole further 31-mer past any such overlap on both
/// sides. It also clears HIV's 43-base R repeat, and a 150-base read still
/// has 27 start positions that cross a point by 2K on both sides. A join
/// through an exact repeat of 2K or more is beyond what single reads of
/// this margin can rule out.
pub(super) const MARGIN: usize = 2 * K;

/// Least reads that must cross the join, however thin the body: one or two
/// could be a single chimeric molecule or its PCR copies.
const MIN_READS: u32 = 3;

/// Whether enough reads cross the join point `join` (the first base of the
/// new run's side for a run at the end, the first body base for a run at
/// the start): at least `MIN_READS`, and a quarter of the body's median
/// count of reads crossing its own points by the same margin. Single reads
/// are used: the index keeps no mate pairing or insert size.
pub(super) fn crossed(seq: &[u8], join: usize, body_after: bool, reads: &dyn ReadHits) -> bool {
    let spans = spans(seq, reads);
    let body = if body_after {
        &spans[join + 1..]
    } else {
        &spans[..join]
    };
    let here = spans[join];
    here >= MIN_READS && here as usize * QUARTER >= median(body) as usize
}

/// For each point x (before base x) of `seq`, the reads that match it
/// base for base from x - `MARGIN` to x + `MARGIN`. Each read placement,
/// found through any of its indexed windows, is extended both ways from
/// that window as far as it matches.
fn spans(seq: &[u8], reads: &dyn ReadHits) -> Vec<u32> {
    let mut seen = HashSet::new();
    let mut delta = vec![0i64; seq.len() + 2];
    for w in 0..=seq.len() - K {
        for (id, pos) in reads.hits(&seq[w..w + K]) {
            if seen.insert((id, w as isize - pos as isize)) {
                let (read, pos) = (reads.read(id), pos as usize);
                let left = seq[..w].iter().rev().zip(read[..pos].iter().rev());
                let right = seq[w..].iter().zip(&read[pos..]);
                let (a, b) = (w - same(left), w + same(right));
                if b >= a + 2 * MARGIN {
                    delta[a + MARGIN] += 1;
                    delta[b - MARGIN + 1] -= 1;
                }
            }
        }
    }
    let mut count = 0i64;
    delta[..=seq.len()]
        .iter()
        .map(|d| {
            count += d;
            count as u32
        })
        .collect()
}

fn same<'a>(pairs: impl Iterator<Item = (&'a u8, &'a u8)>) -> usize {
    pairs.take_while(|(a, b)| a == b).count()
}
