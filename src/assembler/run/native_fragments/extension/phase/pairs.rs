use super::map::Index;
use super::{choose, rc, Reads};

/// Insert gap allowed between the two mates of a spanning pair.
pub(super) const MAX_GAP: i64 = 2000;

/// Both mates of one original pair placed on one sequence, in order:
/// `(left mate, left start, right mate, right start)`.
pub(crate) type Pair<'a> = (&'a [u8], usize, &'a [u8], usize);

/// Map every original pair once. A pair is kept only when both mates place
/// in opposite orientations -- a true spanning pair for junctions between
/// their mapped starts. This is the sole read scan per sequence judged.
pub(crate) fn mapped<'a>(seq: &[u8], reads: &'a Reads) -> Vec<Pair<'a>> {
    let index = Index::new(seq);
    let mut out = Vec::new();
    for chunk in reads.seqs.chunks_exact(4) {
        let (Some(a), Some(b)) = (
            index.map(&chunk[0], &chunk[1]),
            index.map(&chunk[2], &chunk[3]),
        ) else {
            continue;
        };
        if a.1 == b.1 {
            continue;
        }
        let first = (if a.1 { &chunk[0][..] } else { &chunk[1][..] }, a.0);
        let second = (if b.1 { &chunk[2][..] } else { &chunk[3][..] }, b.0);
        let (left, lstart, right, rstart) = if first.1 <= second.1 {
            (first.0, first.1, second.0, second.1)
        } else {
            (second.0, second.1, first.0, first.1)
        };
        let gap = rstart as i64 - (lstart + left.len()) as i64;
        if gap <= MAX_GAP && gap > -(left.len() as i64) {
            out.push((left, lstart, right, rstart));
        }
    }
    out
}

/// A candidate orientation with its contained old spans.
pub(super) type View = (Vec<u8>, Vec<(usize, usize)>);

/// Best orientation of a candidate by contained old bases.
pub(super) fn view(contigs: &[Vec<u8>], seq: &[u8]) -> Option<View> {
    let mut best: Option<View> = None;
    let mut covered_best = 0;
    for oriented in [seq.to_vec(), rc(seq)] {
        let spans: Vec<(usize, usize)> = contigs
            .iter()
            .filter_map(|old| choose::position(old, &oriented).map(|a| (a, a + old.len())))
            .collect();
        let covered: usize = spans.iter().map(|(a, b)| b - a).sum();
        if best.is_none() || covered > covered_best {
            covered_best = covered;
            best = Some((oriented, spans));
        }
    }
    best.filter(|(_, spans)| !spans.is_empty())
}
