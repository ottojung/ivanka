use super::branch::ForkSet;
use super::path::Step;
use super::phase;
use super::{probe, summarize, update, CycleTracker, HashSet, Reads};

#[derive(Default)]
pub(super) struct Round {
    right_stalled: bool,
    left_stalled: bool,
    cycles: CycleTracker,
    pub(super) supporting: HashSet<u32>,
    blocked: Option<HashSet<u32>>,
    pub(super) forked: ForkSet,
}

mod advance;
mod stall;
mod step;

impl Round {
    pub(super) fn new(blocked: Option<HashSet<u32>>) -> Self {
        Self {
            blocked,
            ..Self::default()
        }
    }

    /// Hide the mates of reads that belong to the opposite phasing walk.
    pub(super) fn exclude_mates(&mut self, opposite: Option<&HashSet<u32>>) {
        if !cfg!(feature = "mate-phase-extension") {
            return;
        }
        let Some(opposite) = opposite else { return };
        let blocked = self.blocked.get_or_insert_with(HashSet::new);
        blocked.extend(opposite.iter().map(|id| id ^ 1));
    }
}
