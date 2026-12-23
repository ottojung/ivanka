//! One candidate join: best oriented overlap, guarded by witness evidence.

use super::duplicate::duplicate;
use super::merge::merge;
use super::overlap;
use super::rc;
use super::witness;
use super::MIN_WITNESS;

/// Return the joined sequence when two entries are collinear pieces of one
/// haplotype, or `None` when the overlap is short, diverged, duplicated or
/// indistinguishable from a shared repeat.
pub(super) fn candidate(x: &[u8], y: &[u8], others: &[&[u8]]) -> Option<Vec<u8>> {
    let mut best: Option<(overlap::Overlap, Vec<u8>, Vec<u8>)> = None;
    for flip_x in [false, true] {
        let xs = if flip_x { rc(x) } else { x.to_vec() };
        for flip_y in [false, true] {
            let ys = if flip_y { rc(y) } else { y.to_vec() };
            if duplicate(&xs, &ys) {
                continue;
            }
            let Some(ov) = overlap::best(&xs, &ys) else {
                continue;
            };
            if best.as_ref().is_none_or(|b| ov.len > b.0.len) {
                best = Some((ov, xs.clone(), ys));
            }
        }
    }
    let (ov, xs, ys) = best?;
    let region = (ov.x0, ov.x0 + ov.len);
    if witness::count(&xs, region, others) < MIN_WITNESS {
        return None;
    }
    let joined = merge(&xs, &ys, &ov);
    let longest = xs.len().max(ys.len());
    (joined.len() > longest + super::MIN_EXTENSION).then_some(joined)
}
