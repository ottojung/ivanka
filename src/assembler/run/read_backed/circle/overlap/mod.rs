use super::{breakpoint, seam, support, Reads, K};
mod near_cycle;
pub(super) use near_cycle::repair as repair_redundant;
/// A closed path repeats an exact suffix at its beginning.
pub(super) fn length(sequence: &[u8], min: usize, max: usize) -> Option<usize> {
    (min..=max.min(sequence.len() / 2))
        .rev()
        .find(|&n| sequence[..n] == sequence[sequence.len() - n..])
}
#[cfg(test)]
mod tests;
