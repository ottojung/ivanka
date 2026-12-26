//! Sharpen a fragment-coverage reopening point to the read-rejected seam.
use super::locate::run_cut;
use super::SPAN;

/// Windows inspected on either side of the coverage-dip centre.
const RADIUS: usize = 2 * SPAN;

/// A coverage dip bounds the origin only to about a fragment length, and a
/// cut a few bases off a repeat seam leaves an end made of the wrong copy,
/// which no read extends. When the windows near the dip hold exactly one
/// run that no read covers, reopen inside it as `locate` would, so both new
/// ends lie in read-covered sequence. Otherwise the dip centre stands.
pub(crate) fn refine(core: &[u8], dip: usize, present: impl FnMut(&[u8]) -> bool) -> usize {
    let size = core.len();
    let span = 2 * RADIUS + SPAN;
    if size < 2 * span || dip >= size {
        return dip;
    }
    let start = (dip + size - RADIUS) % size;
    let local: Vec<u8> = (0..span).map(|i| core[(start + i) % size]).collect();
    run_cut(&local, present).map_or(dip, |cut| (start + cut) % size)
}
