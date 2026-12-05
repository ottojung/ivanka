/// Match only the existing candidate/read overlap; no overhang is emitted.
pub(super) fn matches(sequence: &[u8], read: &[u8], start: isize) -> bool {
    let read_start = (-start).max(0) as usize;
    let seq_start = start.max(0) as usize;
    let length = read
        .len()
        .saturating_sub(read_start)
        .min(sequence.len().saturating_sub(seq_start));
    if length < 2 * super::K {
        return false;
    }
    let differences = sequence[seq_start..seq_start + length]
        .iter()
        .zip(&read[read_start..read_start + length])
        .filter(|&(a, b)| a != b)
        .count();
    differences <= length / 20
}
