// Sequence-level near-identity prefers the better-evidenced near-copy.
mod kmers;

pub(super) struct Nies {
    kmers: Vec<Vec<u64>>,
}

impl Nies {
    pub(super) fn new(contigs: &[Vec<u8>]) -> Self {
        Self {
            kmers: contigs.iter().map(|seq| kmers::canonical(seq)).collect(),
        }
    }

    pub(super) fn prefer(
        &self,
        masks: &[u16],
        eligible: &[bool],
        selected: u16,
        current: usize,
    ) -> usize {
        if self.kmers.len() <= current {
            return current;
        }
        let mut best = current;
        let mut support = exclusive(masks, current);
        for (i, &is_eligible) in eligible.iter().enumerate() {
            let bit = 1u16 << i;
            let peer = exclusive(masks, i);
            let near = kmers::near(&self.kmers[current], &self.kmers[i]);
            if i == current || !is_eligible || selected & bit != 0 || !near {
                continue;
            }
            if peer > support || (peer == support && best != current && i < best) {
                best = i;
                support = peer;
            }
        }
        best
    }
}

fn exclusive(masks: &[u16], i: usize) -> usize {
    let bit = 1u16 << i;
    masks.iter().filter(|&&mask| mask == bit).count()
}

#[cfg(all(test, feature = "nies"))]
mod tests;
