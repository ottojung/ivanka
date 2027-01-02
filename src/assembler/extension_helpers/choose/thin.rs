/// Whether one extension column is taken: `None` stops; `Some(last)` takes
/// the leading base, and `last` ends this round's extension after it.
///
/// Ordinarily the leading base needs `min_cov` reads. In a thin sample
/// (`thin`: no seed k-mer was SOLID, so the seed floor was lowered) every
/// column that some read reaches is taken, because at 5- to 13-fold depth an
/// end often has fewer than four reads and within-patient diversity or a
/// read error splits them:
/// - when every read at the column agrees (one read is then enough), the
///   walk goes on;
/// - when the reads disagree, only the leading base is taken (on a tie, the
///   first of A, C, G, T), and the round ends there: the next round collects
///   the overlaps again (near-exact when fewer than four are exact), so reads
///   carrying another base count again past it. At such depth a tie is two
///   strains or an error, and either base keeps the end going, which is what
///   the depth allows.
///
/// Only the ordinary walks (`min_ratio` 1) may be thin; the 2:1 majority
/// that caller-supplied seeds keep is unchanged (see `probe::scan`).
pub(super) fn column(
    sorted: &[usize; 4],
    min_cov: usize,
    min_ratio: usize,
    thin: bool,
) -> Option<bool> {
    if sorted[0] >= min_cov && sorted[0] >= min_ratio.saturating_mul(sorted[1]) {
        return Some(false);
    }
    if !thin || sorted[0] == 0 {
        return None;
    }
    Some(sorted[1] > 0)
}
