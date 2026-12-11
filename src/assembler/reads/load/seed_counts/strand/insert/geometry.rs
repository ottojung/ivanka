/// The base of the reverse-complemented second mate at `index`.
pub(super) fn mate_base(second: &[u8], index: usize) -> u8 {
    match second[second.len() - 1 - index] {
        b'A' => b'T',
        b'C' => b'G',
        b'G' => b'C',
        b'T' => b'A',
        other => other,
    }
}

/// Matching bases between `first` and the reverse complement of `second`
/// when that reverse complement starts at `shift` relative to `first`.
pub(super) fn matches(first: &[u8], second: &[u8], shift: isize) -> usize {
    let start = shift.max(0) as usize;
    let end = (first.len() as isize).min(shift + second.len() as isize);
    if end <= start as isize {
        return 0;
    }
    (start..end as usize)
        .filter(|&i| first[i] == mate_base(second, (i as isize - shift) as usize))
        .count()
}

/// Overlap length of the two reads at `shift`.
pub(super) fn overlap(first: usize, second: usize, shift: isize) -> usize {
    let start = shift.max(0) as usize;
    let end = (first as isize).min(shift + second as isize);
    if end <= start as isize {
        0
    } else {
        end as usize - start
    }
}
