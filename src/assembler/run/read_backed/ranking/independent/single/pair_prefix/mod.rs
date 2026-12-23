//! Truth-free pair-prefix multiplicity of one supplementary component.
//!
//! PCR copies of one original fragment share both 5' read prefixes. The
//! largest such group separates amplification bias from independent
//! fragment evidence without a UMI, molecule label, truth span or reference.

#[cfg(feature = "independent-pair-prefix-consumption-experiment")]
pub(super) mod consume;
mod endpoint;
mod report;
mod summary;
#[cfg(feature = "independent-pair-prefix-tolerant-experiment")]
pub(super) mod tolerant;

pub(super) use self::endpoint::{canonical, key, Key};
pub(super) use self::report::line;
pub(super) use self::summary::{summarize, Support};
use super::{Index, Reads};

pub(super) const PREFIX: usize = 20;
pub(super) const AMPLIFIED_AT: usize = 10;
pub(super) const DUP_FLOOR: usize = 5;
const PAIR_LIMIT: usize = 80_000;

pub(super) fn keys<'a>(
    component: &'a Index<'_>,
    reads: &'a Reads,
) -> impl Iterator<Item = Key> + 'a {
    reads
        .seqs
        .as_chunks::<4>()
        .0
        .iter()
        .take(PAIR_LIMIT)
        .filter(|pair| component.member_pair(pair.as_slice()))
        .map(|pair| key(pair))
}

pub(super) fn support(component: &Index<'_>, reads: &Reads) -> Support {
    summarize(keys(component, reads))
}
