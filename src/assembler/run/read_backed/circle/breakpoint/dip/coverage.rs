use super::index::Index;
use super::place::mate;
use super::Reads;

/// Too few placed fragments cannot establish a coverage profile.
const MIN_FRAGMENTS: usize = 50;

/// Fragment coverage over the cycle from uniquely placed inward pairs.
pub(super) fn coverage(sequence: &[u8], reads: &Reads) -> Option<Vec<u32>> {
    let length = sequence.len();
    let index = Index::new(sequence);
    let mut coverage = vec![0u32; length];
    let mut fragments = 0usize;
    let (mut left, mut right) = (Vec::new(), Vec::new());
    for pair in reads.seqs.as_chunks::<4>().0 {
        if !mate(&index, &pair[0], &pair[1], &mut left)
            || !mate(&index, &pair[2], &pair[3], &mut right)
            || left.len() != 1
            || right.len() != 1
        {
            continue;
        }
        let (a, a_forward) = left[0];
        let (b, b_forward) = right[0];
        let (start, end) = match (a_forward, b_forward) {
            (true, false) => (a, b + pair[2].len()),
            (false, true) => (b, a + pair[0].len()),
            _ => continue,
        };
        let (mut start, mut end) = (start % length, end % length);
        let span = (end + length - start) % length;
        if span == 0 {
            continue;
        }
        if span > length / 2 {
            std::mem::swap(&mut start, &mut end);
        }
        if start < end {
            for slot in &mut coverage[start..end] {
                *slot += 1;
            }
        } else {
            for slot in &mut coverage[start..] {
                *slot += 1;
            }
            for slot in &mut coverage[..end] {
                *slot += 1;
            }
        }
        fragments += 1;
    }
    (fragments >= MIN_FRAGMENTS).then_some(coverage)
}
