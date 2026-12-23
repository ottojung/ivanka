//! Phase witnesses: positions where another contig disagrees with the overlap.

use super::diagonal;
use super::rc;
use std::collections::BTreeSet;

/// Distinct positions in `region` where some other contig carries another
/// base. A shared repeat has none; a haplotype-specific interval has many.
pub(super) fn count(x: &[u8], region: (usize, usize), others: &[&[u8]]) -> usize {
    let mut positions = BTreeSet::new();
    for other in others {
        let reverse = rc(other);
        let forward_hit = diagonal::strongest(x, other, region);
        let reverse_hit = diagonal::strongest(x, &reverse, region);
        let (z, d) = match (forward_hit, reverse_hit) {
            (Some(f), Some(r)) if r.1 > f.1 => (reverse, r.0),
            (Some(f), _) => (other.to_vec(), f.0),
            (None, Some(r)) => (reverse, r.0),
            (None, None) => continue,
        };
        for i in region.0..region.1 {
            let j = i as i64 - d;
            if j >= 0 && (j as usize) < z.len() && x[i] != z[j as usize] {
                positions.insert(i);
            }
        }
    }
    positions.len()
}
