//! Keep alternate haplotype contigs strictly inside the polished dominant one.
//!
//! Two near-full-length haplotypes whose ends are staggered, or equal, are
//! merged downstream by a whole-overlap alignment whose memory grows with the
//! product of their lengths; when one strictly contains the other the merge
//! is a cheap containment step instead. Only the dominant contig is polished
//! to its read-supported ends, so each alternate that reaches within
//! `MARGIN` bases of one of those ends gives back the few terminal bases that
//! make it overhang. Placement uses only exact k-mer anchors between the two
//! contigs, so no reference is consulted.
use super::{rc, Entry};
use std::collections::HashSet;

const K: usize = 21;
const MARGIN: isize = 20;
const WINDOW: usize = 300;

pub(super) fn nest(entries: &mut [Entry], dominant: usize) {
    let primary = entries[dominant].1.clone();
    let index: HashSet<&[u8]> = primary.windows(K).collect();
    for (i, entry) in entries.iter_mut().enumerate() {
        if i == dominant || entry.1.len() < 2 * WINDOW || primary.len() < 2 * WINDOW {
            continue;
        }
        let flip = shared(&rc(&entry.1), &index) > shared(&entry.1, &index);
        let mut seq = if flip { rc(&entry.1) } else { entry.1.clone() };
        if let Some(cut) = excess(&seq, &primary) {
            seq.drain(..cut);
        }
        if let Some(cut) = excess(&rc(&seq), &rc(&primary)) {
            seq.truncate(seq.len() - cut);
        }
        entry.1 = if flip { rc(&seq) } else { seq };
    }
}

/// Bases of `seq` to drop so that it starts at least `MARGIN` inside
/// `primary`, placed by the first anchor unique near both starts.
pub(super) fn excess(seq: &[u8], primary: &[u8]) -> Option<usize> {
    let head = &primary[..(2 * WINDOW).min(primary.len())];
    let offset = (0..WINDOW.min(seq.len().saturating_sub(K))).find_map(|i| {
        let kmer = &seq[i..i + K];
        let mut hits = head.windows(K).enumerate().filter(|(_, w)| *w == kmer);
        match (hits.next(), hits.next()) {
            (Some((p, _)), None) => Some(p as isize - i as isize),
            _ => None,
        }
    })?;
    let cut = (MARGIN - offset).max(0) as usize;
    (cut > 0 && cut < WINDOW).then_some(cut)
}

fn shared(seq: &[u8], index: &HashSet<&[u8]>) -> usize {
    seq.windows(K)
        .step_by(97)
        .filter(|w| index.contains(w))
        .count()
}
