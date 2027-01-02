use super::map::{Index, Pair, Votes, MAX_GAP};
use super::{choose, rc, rolling_canonical_kmers, Reads};

/// Map every original pair once. A pair is kept only when both mates place
/// in opposite orientations -- a true spanning pair for junctions between
/// their mapped starts. This is the sole read scan per sequence judged.
pub(super) fn mapped<'a>(seq: &[u8], reads: &'a Reads) -> Vec<Pair<'a>> {
    let index = Index::new(seq);
    let mut out = Vec::new();
    let mut kmers: Vec<u64> = Vec::new();
    let mut votes = Votes::default();
    for chunk in reads.seqs.chunks_exact(4) {
        kmers.clear();
        kmers.extend(rolling_canonical_kmers(&chunk[0]));
        let a = index.map(&kmers, chunk[0].len(), &mut votes);
        kmers.clear();
        kmers.extend(rolling_canonical_kmers(&chunk[2]));
        let b = index.map(&kmers, chunk[2].len(), &mut votes);
        let (Some(a), Some(b)) = (a, b) else {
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
        let fits = gap <= MAX_GAP && gap > -(left.len() as i64);
        out.extend(fits.then_some((left, lstart, right, rstart)));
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
