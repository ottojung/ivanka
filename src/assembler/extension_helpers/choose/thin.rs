/// Whether one extension column is taken: `None` stops; `Some(last)` takes
/// the leading base, and `last` ends this round's extension after it.
///
/// Ordinarily the leading base needs `min_cov` reads. In a thin sample
/// (`thin`: no seed k-mer was SOLID, so the seed floor was lowered) two
/// further cases are taken, because at 5- to 13-fold depth an end often has
/// fewer than four reads, and within-patient diversity splits them:
/// - every read at the column agrees (one read is then enough), and the
///   walk goes on;
/// - at least `min_cov` reads reach the column and the leading base has
///   strictly more of them than any other. Only that base is taken: the
///   next round collects the overlaps again (near-exact when fewer than
///   four are exact), so reads carrying the other base count again past it;
/// - fewer than `min_cov` reads reach the column, but at least two carry the
///   leading base and it has at least twice the reads of any other: a 2 to 1
///   split of three reads is a read error, not a second strain. As above,
///   only that base is taken.
///
/// Only the ordinary walks (`min_ratio` 1) may be thin; the 2:1 majority
/// that caller-supplied seeds keep is unchanged (see `probe::scan`).
pub(super) fn column(
    counts: &[usize; 4],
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
    if sorted[1] == 0 {
        return Some(false);
    }
    let reach: usize = counts.iter().sum();
    let plurality = reach >= min_cov && sorted[0] > sorted[1];
    let majority = sorted[0] >= 2 && sorted[0] >= 2 * sorted[1];
    (plurality || majority).then_some(true)
}
