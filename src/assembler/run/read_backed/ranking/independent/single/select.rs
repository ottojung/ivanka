use super::{choice, supplement, Reads, Statistics};

pub(in super::super) struct Selected {
    pub(super) index: usize,
    pub(super) repair_cycle: bool,
}

pub(in super::super) fn choose(
    contigs: &[Vec<u8>],
    reads: &Reads,
    stats: &Statistics,
    eligible: &[bool],
    primary: usize,
    sequence: &[u8],
    masks: &[u16],
) -> Vec<Selected> {
    let mut result = choice::additional(masks, eligible, primary, 15)
        .into_iter()
        .map(|index| Selected {
            index,
            repair_cycle: false,
        })
        .collect::<Vec<_>>();
    if result.is_empty() {
        result.extend(supplement(
            contigs, reads, stats, eligible, primary, sequence, masks,
        ));
    }
    result
}
