use super::{Votes, MIN_ANCHOR};
use std::cmp::Reverse;

pub(super) type Best = (usize, bool, Reverse<u64>, i64);

/// Fold one read's touched votes into the per-contig best placement.
pub(super) fn absorb(votes: &Votes, seqs: &[&[u8]], chunk: &[Vec<u8>], best: &mut [Option<Best>]) {
    for (sid, mate, forward, off, count) in entries(votes) {
        if count < MIN_ANCHOR {
            continue;
        }
        let read_len = chunk[mate * 2].len();
        if off < 0 || off as usize + read_len > seqs[sid].len() {
            continue;
        }
        let candidate = (count, forward, Reverse(off as u64), off);
        let entry = &mut best[sid * 2 + mate];
        if entry.is_none_or(|b| candidate > b) {
            *entry = Some(candidate);
        }
    }
}

/// One `(contig, mate, forward, offset, count)` per distinct touched slot.
fn entries(votes: &Votes) -> impl Iterator<Item = (usize, usize, bool, i64, usize)> + '_ {
    votes.touched.iter().map(move |&packed| {
        let array = (packed >> 32) as usize;
        let within = (packed & 0xffff_ffff) as usize;
        (
            array / 4,
            (array % 4) / 2,
            array % 2 == 1,
            within as i64 - votes.bias as i64,
            votes.counts[array * votes.width + within] as usize,
        )
    })
}
