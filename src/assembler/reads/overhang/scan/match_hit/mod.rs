use super::K;

/// Bases next to the contig end that alone decide a thin sample's match.
pub(super) const THIN_WINDOW: usize = 150;

// A read contributes only when its full overlap matches and leaves a suffix:
// exactly, or (`tolerant`) with a few substitutions, at most one in 40 bases
// and never fewer than two, so one sequencing error no longer hides a read.
// In a thin sample (`thin`, tolerant only) a read also counts when the last
// THIN_WINDOW bases of its overlap match that way: a 250 to 300 nt read has
// its error-rich 3' end deep inside the contig, where a few errors more would
// otherwise hide one of the two or three reads a thin end has.
pub(super) fn matching_suffix<'a>(
    contig: &[u8],
    read: &'a [u8],
    q: usize,
    pos: usize,
    tolerant: bool,
    thin: bool,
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
    let near = |from: usize| {
        let mismatches = shared[from..]
            .iter()
            .zip(&contig[begin + from..])
            .filter(|(a, b)| a != b)
            .count();
        mismatches <= ((overlap - from) / 40).max(2)
    };
    let window = overlap.saturating_sub(THIN_WINDOW);
    (near(0) || (thin && window > 0 && near(window))).then(|| &read[read_start + overlap..])
}

#[cfg(test)]
mod tests;
