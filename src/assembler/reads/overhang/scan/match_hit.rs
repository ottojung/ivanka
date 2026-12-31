use super::K;

// A read contributes only when its full overlap matches and leaves a suffix:
// exactly, or (`tolerant`) with a few substitutions, at most one in 40 bases
// and never fewer than two, so one sequencing error no longer hides a read.
pub(super) fn matching_suffix<'a>(
    contig: &[u8],
    read: &'a [u8],
    q: usize,
    pos: usize,
    tolerant: bool,
) -> Option<&'a [u8]> {
    let (begin, read_start) = if q >= pos { (q - pos, 0) } else { (0, pos - q) };
    let overlap = contig.len() - begin;
    if overlap < K || read_start + overlap >= read.len() {
        return None;
    }
    let shared = &read[read_start..read_start + overlap];
    if !tolerant {
        return (shared == &contig[begin..]).then(|| &read[read_start + overlap..]);
    }
    let allowed = (overlap / 40).max(2);
    let mismatches = shared
        .iter()
        .zip(&contig[begin..])
        .filter(|(a, b)| a != b)
        .count();
    (mismatches <= allowed).then(|| &read[read_start + overlap..])
}
