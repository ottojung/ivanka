use super::branch::Fork;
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
    pub(super) forked: Option<Fork>,
}

mod advance;
mod stall;

impl Round {
    pub(super) fn new(blocked: Option<HashSet<u32>>) -> Self {
        Self {
            blocked,
            ..Self::default()
        }
    }

    pub(super) fn step(
        &mut self,
        seq: &mut Vec<u8>,
        reads: &Reads,
        cov: usize,
        ratio: usize,
    ) -> Step {
        let allowed = self.blocked.as_ref();
        let proposal = probe::scan(
            seq,
            reads,
            self.right_stalled,
            self.left_stalled,
            cov,
            ratio,
            allowed,
        );
        // Once a contig covers every possible read, extending the opposite
        // end cannot change the last read-length bases at a stalled end.
        let full = seq.len() >= reads.max_read_len;
        self.right_stalled |= full && proposal.right.is_empty();
        self.left_stalled |= full && proposal.left.is_empty();
        if proposal.right.is_empty() && proposal.left.is_empty() {
            stall::stalled(seq, &proposal);
            // With no extension, the same immutable reads and contig produce
            // the same result next iteration. A second probe is redundant.
            return Step::Stop;
        }
        phase::decide(&mut self.blocked, &mut self.forked, seq, &proposal);
        self.advance(seq, &proposal, reads)
    }
}
