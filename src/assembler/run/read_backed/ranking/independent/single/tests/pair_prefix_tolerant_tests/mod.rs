mod component;
mod controls;
mod edges;
mod jackpot;
mod low_depth;
mod neighbours;
mod order;
mod report;
mod summary_edges;

pub(super) use super::pair_prefix;
pub(super) use super::{contig, pair, reads, Index};

pub(super) fn mutate_left(
    mut key: pair_prefix::Key,
    position: usize,
    base: u8,
) -> pair_prefix::Key {
    key.0[position] = base;
    pair_prefix::canonical((key.0, key.1), (key.2, key.3))
}

pub(super) fn ab_row(
    panel: &str,
    exact: &pair_prefix::Support,
    tolerant: &pair_prefix::tolerant::Summary,
) {
    eprintln!(
        "AB_PANEL\t{panel}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
        exact.pairs,
        exact.distinct,
        exact.max_multiplicity,
        exact.dup5_pairs,
        tolerant.pairs,
        tolerant.distinct,
        tolerant.max_multiplicity,
        tolerant.dup5_pairs
    );
}
