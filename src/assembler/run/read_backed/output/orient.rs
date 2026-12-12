//! Report every later contig on the strand of the first one, judged only by shared
//! k-mers with it, so haplotypes of one sample never reach the caller in mixed strands.
use super::{rc, Entry, K};
use std::collections::HashSet;

pub(super) fn co_orient(entries: &[Entry]) -> Vec<Entry> {
    let Some((_, first)) = entries.first() else {
        return Vec::new();
    };
    let anchor: HashSet<&[u8]> = first.windows(K).collect();
    let mut out = vec![entries[0].clone()];
    for (header, sequence) in &entries[1..] {
        let reverse = rc(sequence);
        let same = shared(&anchor, sequence);
        let flipped = shared(&anchor, &reverse);
        out.push((
            header.clone(),
            if flipped > same {
                reverse
            } else {
                sequence.clone()
            },
        ));
    }
    out
}

fn shared(anchor: &HashSet<&[u8]>, sequence: &[u8]) -> usize {
    sequence.windows(K).filter(|w| anchor.contains(w)).count()
}

#[cfg(test)]
mod tests;
