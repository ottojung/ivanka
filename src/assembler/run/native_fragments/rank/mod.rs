#[cfg(test)]
mod count_tests;
mod fragments;
mod mates;
mod offer;
mod pair_support;

#[cfg(test)]
use super::tests::{reads, sequence};
pub(super) use super::{rolling_canonical_kmers, Reads};
pub(crate) use fragments::merge;
pub(crate) use mates::pairs;
pub(crate) use pair_support::{counts, has_kmers};
#[cfg(test)]
mod tests;
