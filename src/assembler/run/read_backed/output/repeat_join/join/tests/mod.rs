mod refuse;
mod share;

pub(super) use super::helpers::*;

use super::join_collinear;

fn count(mut entries: Vec<(String, Vec<u8>)>, max: usize) -> usize {
    join_collinear(&mut entries, max);
    entries.len()
}
