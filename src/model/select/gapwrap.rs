//! A wrap whose repeated start came from a close second strain carries its
//! differences as insertions and deletions too, so a letter-by-letter count
//! misses it. Anchor on the start's first word, then align the tail against
//! the start with a narrow band.

/// Length of the start word the tail must repeat exactly to be tried.
const ANCHOR: usize = 31;
/// Widest shift, in letters, the alignment allows.
const BAND: usize = 8;

/// Edits to turn `tail` into a prefix of `start`, inside the band.
fn edits(tail: &[u8], start: &[u8]) -> usize {
    let far = usize::MAX / 2;
    let width = 2 * BAND + 1;
    let mut row: Vec<usize> = (0..width)
        .map(|d| d.checked_sub(BAND).unwrap_or(far))
        .collect();
    for i in 1..=tail.len() {
        let mut next = vec![far; width];
        for d in 0..width {
            let Some(j) = (i + d).checked_sub(BAND) else {
                continue;
            };
            if j > start.len() {
                continue;
            }
            let sub = if j == 0 {
                far
            } else {
                row[d] + usize::from(tail[i - 1] != start[j - 1])
            };
            let del = if d + 1 < width { row[d + 1] + 1 } else { far };
            let ins = if d > 0 && j > 0 { next[d - 1] + 1 } else { far };
            next[d] = sub.min(del).min(ins);
        }
        row = next;
    }
    row.into_iter().min().unwrap_or(far)
}

/// Longest end, at least `min` letters and at most half the contig, that
/// repeats the start with at most one edit in `per` letters.
pub(crate) fn gapped_wrap(seq: &[u8], min: usize, per: usize) -> Option<usize> {
    let last = seq.len().checked_sub(min.max(ANCHOR))?;
    if seq.len() < 2 * ANCHOR {
        return None;
    }
    let word = &seq[..ANCHOR];
    (seq.len() / 2..=last).find_map(|p| {
        let n = seq.len() - p;
        let tail = &seq[p..];
        let start = &seq[..(n + BAND).min(p)];
        (tail[..ANCHOR] == *word && edits(tail, start) * per <= n).then_some(n)
    })
}
