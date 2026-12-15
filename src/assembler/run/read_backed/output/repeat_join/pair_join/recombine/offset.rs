use super::rc;
use std::collections::HashMap;

const K: usize = 31;
const MIN_VOTES: usize = 50;
const MIN_OVERLAP: usize = 500;

/// Best collinear placement of `primary` on `secondary`, with `primary`
/// oriented so the two sequences agree.
///
/// The output entries are not guaranteed to share orientation before the
/// final write, so both orientations are tried. Repeats add several votes,
/// but a genuine collinear region outvotes them. No anchor means the entries
/// are unrelated, not adjacent.
pub(super) fn best(secondary: &[u8], primary: &[u8]) -> Option<(isize, Vec<u8>)> {
    let flipped = rc(primary);
    let forward = shared(secondary, primary);
    let reverse = shared(secondary, &flipped);
    match (forward, reverse) {
        (Some((f, fc)), Some((r, rc_count))) if rc_count > fc => Some((r, flipped)),
        (Some((f, _)), _) => Some((f, primary.to_vec())),
        (None, Some((r, _))) => Some((r, flipped)),
        (None, None) => None,
    }
}

/// Offset and vote count for one fixed orientation.
fn shared(secondary: &[u8], primary: &[u8]) -> Option<(isize, usize)> {
    if secondary.len() < K || primary.len() < K {
        return None;
    }
    let mut index: HashMap<&[u8], Vec<usize>> = HashMap::new();
    for i in 0..=secondary.len() - K {
        index.entry(&secondary[i..i + K]).or_default().push(i);
    }
    let mut votes: HashMap<isize, usize> = HashMap::new();
    for j in 0..=primary.len() - K {
        for &i in index.get(&primary[j..j + K]).unwrap_or(&Vec::new()) {
            *votes.entry(i as isize - j as isize).or_default() += 1;
        }
    }
    let (&offset, &count) = votes.iter().max_by_key(|(_, n)| **n)?;
    if count < MIN_VOTES || overlap(secondary, primary, offset) < MIN_OVERLAP {
        return None;
    }
    Some((offset, count))
}

fn overlap(secondary: &[u8], primary: &[u8], offset: isize) -> usize {
    let start = offset.max(0) as usize;
    let end = (primary.len() as isize + offset).min(secondary.len() as isize);
    (end - start as isize).max(0) as usize
}
