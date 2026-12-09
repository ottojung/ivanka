use super::{probe, update, Reads, Round, Step};

impl Round {
    /// Consume one probe proposal; support is registered only after the
    /// cycle-safe path has been constructed.
    pub(super) fn advance(
        &mut self,
        seq: &mut Vec<u8>,
        proposal: &probe::Probe,
        reads: &Reads,
    ) -> Step {
        match update::step(seq, proposal, &mut self.cycles, reads, &mut self.supporting) {
            update::Outcome::Advance(next) => {
                *seq = next;
                Step::Continue
            }
            update::Outcome::Stop(next) => {
                if let Some(next) = next {
                    *seq = next;
                }
                Step::Stop
            }
            update::Outcome::Reject => Step::Reject,
        }
    }
}
