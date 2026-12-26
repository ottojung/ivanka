//! Sharpen a fragment-coverage reopening point to the read-rejected seam.
use super::locate::run_cut;
use super::SPAN;

/// Farthest a sharpened cut may move from the coverage-dip centre.
pub(crate) const RADIUS: usize = 2 * SPAN;

/// A coverage dip bounds the origin only to about a fragment length, and a
/// cut a few bases off a repeat seam leaves an end made of the wrong copy,
/// which no read extends. When the stretch within `RADIUS` of the dip holds
/// exactly one run of windows that no read covers, and both edges of the
/// stretch are read-covered (so the run is whole), reopen inside it as
/// `locate` would: both new ends then lie in read-covered sequence.
/// Otherwise the dip centre stands.
pub(crate) fn refine(core: &[u8], dip: usize, mut present: impl FnMut(&[u8]) -> bool) -> usize {
    let size = core.len();
    let span = 2 * (RADIUS + SPAN);
    if size < 2 * span || dip >= size {
        return dip;
    }
    let start = (dip + size - RADIUS - SPAN) % size;
    let local: Vec<u8> = (0..span).map(|i| core[(start + i) % size]).collect();
    if !present(&local[..SPAN]) || !present(&local[span - SPAN..]) {
        return dip;
    }
    run_cut(&local, present).map_or(dip, |cut| (start + cut) % size)
}
