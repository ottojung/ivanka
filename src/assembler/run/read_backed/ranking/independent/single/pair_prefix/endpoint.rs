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

pub(crate) fn key(pair: &[Vec<u8>]) -> Key {
    let (left, left_len) = prefix(pair[0].as_slice().min(pair[1].as_slice()));
    let (right, right_len) = prefix(pair[2].as_slice().min(pair[3].as_slice()));
    if (left, left_len) <= (right, right_len) {
        (left, left_len, right, right_len)
    } else {
        (right, right_len, left, left_len)
    }
}
