use std::collections::hash_map::Entry;
use std::collections::HashMap;

/// Each identity's chosen (read, mate) pair and its mate's distinct-pair support.
pub(super) type Mates<'a> = HashMap<&'a [u8], ((&'a [u8], &'a [u8]), usize)>;

/// Keep the better-supported mate; an equal one never replaces the first.
pub(super) fn offer<'a>(
    found: &mut Mates<'a>,
    id: &'a [u8],
    pair: (&'a [u8], &'a [u8]),
    votes: usize,
) {
    match found.entry(id) {
        Entry::Vacant(slot) => {
            slot.insert((pair, votes));
        }
        Entry::Occupied(mut slot) if votes > slot.get().1 => {
            slot.insert((pair, votes));
        }
        Entry::Occupied(_) => {}
    }
}
