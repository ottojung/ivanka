use super::containment::terminal_extension;
use super::family::family_max_support;

/// A terminal extension is preferred only when it brings read support for the
/// added sequence. Tiny end-polish is accepted as near-identical; longer tails
/// must carry at least half of the shorter path's support density, so a mosaic
/// tail with a handful of reads is not preferred.
pub(crate) fn supported_terminal_extension(
    short: &[u8],
    short_reads: usize,
    long: &[u8],
    long_reads: usize,
) -> bool {
    if long_reads < short_reads || !terminal_extension(short, long) {
        return false;
    }
    let extension = long.len() - short.len();
    if extension * 100 <= short.len() {
        return true;
    }
    (long_reads - short_reads) * 2 * short.len() >= extension * short_reads
}

/// Reserve a path only when it is a supported terminal extension and the
/// best-supported member of that near-identical component family.
pub(crate) fn preferred(candidates: &[(usize, (Vec<u8>, usize))], index: usize) -> bool {
    let (seq, reads) = &candidates[index].1;
    candidates
        .iter()
        .enumerate()
        .any(|(j, (_, (other, other_reads)))| {
            j != index
                && other.len() < seq.len()
                && supported_terminal_extension(other, *other_reads, seq, *reads)
                && family_max_support(candidates, other) <= *reads
        })
}
