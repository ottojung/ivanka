//! Every pair-prefix key exactly one substitution away.
use super::{canonical, Key};

pub(crate) fn neighbours(key: Key) -> impl Iterator<Item = Key> {
    let (first, second) = ((key.0, key.1), (key.2, key.3));
    let mut out = Vec::new();
    let ends = [(first.0, first.1, second), (second.0, second.1, first)];
    for (bytes, len, other) in ends {
        for position in 0..len as usize {
            for base in [b'A', b'C', b'G', b'T'] {
                if base == bytes[position] {
                    continue;
                }
                let mut changed = bytes;
                changed[position] = base;
                out.push(canonical((changed, len), other));
            }
        }
    }
    out.into_iter()
}
