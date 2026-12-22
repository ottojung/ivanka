//! Exact 5' pair-prefix key.
use super::PREFIX;

/// Exact pair of 5' prefixes. Lengths are kept so a short read cannot
/// collide with a longer one, and the mates are ordered so a strand swap
/// keeps the key.
pub(crate) type Key = ([u8; PREFIX], u8, [u8; PREFIX], u8);

fn prefix(read: &[u8]) -> ([u8; PREFIX], u8) {
    let mut bytes = [0; PREFIX];
    let len = read.len().min(PREFIX);
    bytes[..len].copy_from_slice(&read[..len]);
    (bytes, len as u8)
}

/// Order the two mate prefixes so the key is invariant under mate swap.
pub(crate) fn canonical(left: ([u8; PREFIX], u8), right: ([u8; PREFIX], u8)) -> Key {
    if left <= right {
        (left.0, left.1, right.0, right.1)
    } else {
        (right.0, right.1, left.0, left.1)
    }
}

pub(crate) fn key(pair: &[Vec<u8>]) -> Key {
    canonical(
        prefix(pair[0].as_slice().min(pair[1].as_slice())),
        prefix(pair[2].as_slice().min(pair[3].as_slice())),
    )
}
