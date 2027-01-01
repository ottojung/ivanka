use super::K;
mod banded;

/// Bases next to the contig end that alone decide a thin sample's match.
pub(super) const THIN_WINDOW: usize = 150;

/// How closely a read's overlap must match the contig end.
#[derive(Clone, Copy)]
pub(super) struct Rule {
    pub(super) tolerant: bool,
    pub(super) thin: bool,
    pub(super) gapped: bool,
}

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
    rule: Rule,
) -> Option<&'a [u8]> {
    let Rule {
        tolerant,
        thin,
        gapped,
    } = rule;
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
    if near(0) || (thin && window > 0 && near(window)) {
        return Some(&read[read_start + overlap..]);
    }
    // A thin end no read reaches otherwise (`gapped`) aligns its whole
    // overlap with gaps, from where the read's start lies on the contig.
    (thin && gapped)
        .then(|| banded::suffix(contig, read, begin, read_start))
        .flatten()
}

#[cfg(test)]
mod banded_tests;
#[cfg(test)]
mod tests;
