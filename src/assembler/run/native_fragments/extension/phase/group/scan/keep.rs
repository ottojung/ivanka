use super::best::Best;
use super::{Pair, MAX_GAP};

/// Keep the pairs both mates place on opposite orientations with a plausible
/// insert gap, exactly as `pairs::mapped` does for one contig.
pub(super) fn pairs<'a>(chunk: &'a [Vec<u8>], best: &[Option<Best>], out: &mut [Vec<Pair<'a>>]) {
    for (sid, slots) in best.chunks_exact(2).enumerate() {
        let (Some(a), Some(b)) = (slots[0], slots[1]) else {
            continue;
        };
        if a.1 == b.1 {
            continue;
        }
        let first = (
            if a.1 { &chunk[0][..] } else { &chunk[1][..] },
            a.3 as usize,
        );
        let second = (
            if b.1 { &chunk[2][..] } else { &chunk[3][..] },
            b.3 as usize,
        );
        let (left, lstart, right, rstart) = if first.1 <= second.1 {
            (first.0, first.1, second.0, second.1)
        } else {
            (second.0, second.1, first.0, first.1)
        };
        let gap = rstart as i64 - (lstart + left.len()) as i64;
        if gap <= MAX_GAP && gap > -(left.len() as i64) {
            out[sid].push((left, lstart, right, rstart));
        }
    }
}
