use super::{choice, supplement, Entry, Reads, Statistics};
pub(in super::super) fn choose(
    contigs: &[Vec<u8>],
    reads: &Reads,
    stats: &Statistics,
    eligible: &[bool],
    primary: usize,
    sequence: &[u8],
    masks: &[u16],
) -> Vec<usize> {
    let mut result = choice::additional(masks, eligible, primary, 15);
    if result.is_empty() {
        result.extend(supplement(
            contigs, reads, stats, eligible, primary, sequence, masks,
        ));
    }
    result
}

pub(in super::super) fn emit(
    output: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    additional: Vec<usize>,
    reads: &Reads,
    stats: &Statistics,
) {
    for index in additional {
        let seq = &contigs[index];
        eprintln!(
            "IVANKA_INDEPENDENT_CONDITIONED_PAIR component={index} len={}",
            seq.len()
        );
        if let Some(repaired) = super::super::super::super::output::repair_secondary(
            index,
            seq,
            &stats.depth[index],
            reads,
        ) {
            output.push(repaired);
            continue;
        }
        output.push((
            format!(">ivanka_{} len={}", index + 1, seq.len()),
            seq.clone(),
        ));
    }
}
