use super::{phase, probe, Reads, Round, Step};

impl Round {
    pub(in crate::assembler::extension) fn step(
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
            super::stall::stalled(seq, &proposal);
            // With no extension, the same immutable reads and contig produce
            // the same result next iteration. A second probe is redundant.
            return Step::Stop;
        }
        phase::decide(&mut self.blocked, &mut self.forked, seq, &proposal);
        self.advance(seq, &proposal, reads)
    }
}
