//! Truth-free pair-prefix multiplicity of one supplementary component.
//!
//! PCR copies of one original fragment share both 5' read prefixes. The
//! largest such group separates amplification bias from independent
//! fragment evidence without a UMI, molecule label, truth span or reference.

mod endpoint;
mod report;
mod summary;

pub(super) use self::endpoint::{key, Key};
pub(super) use self::report::line;
pub(super) use self::summary::{summarize, Support};
use super::{Index, Reads};

pub(super) const PREFIX: usize = 20;
pub(super) const AMPLIFIED_AT: usize = 10;
pub(super) const DUP_FLOOR: usize = 5;
const PAIR_LIMIT: usize = 80_000;

pub(super) fn support(component: &Index<'_>, reads: &Reads) -> Support {
    let pairs = reads.seqs.as_chunks::<4>().0.iter().take(PAIR_LIMIT);
    summarize(
        pairs
            .filter(|pair| component.member_pair(pair.as_slice()))
            .map(|pair| key(pair)),
    )
}
