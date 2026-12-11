//! Experimental retained-copy tie-break for mutually near-identical contigs.
//!
//! The ordinary greedy choice ranks a component by how many assignable pairs it
//! shares with the selected set. A near-copy can win that count through
//! co-occurrence alone while having no pair that is exclusive to it. When a
//! mutually near-identical alternative does have exclusive pair support, prefer
//! that alternative instead. This is a retained-copy preference, not a new
//! abundance estimate, and it stays behind a default-off feature.

mod measure;
mod prefer;
#[cfg(test)]
mod tests;

pub(super) use prefer::prefer;

/// Haplotype-scale contigs only; short shadows have their own rules.
const MINIMUM_CONTIG: usize = 500;
/// Lengths may differ by at most one percent.
const LENGTH_PERCENT: usize = 99;
/// Each contig must share at least this percentage of its canonical k-mers.
/// A majority overlap identifies alternative reconstructions of one region;
/// in the preserved s015 retained set alternatives share 60-90% while the
/// primary shares at most 24%.
const CONTAINMENT_PERCENT: usize = 50;
