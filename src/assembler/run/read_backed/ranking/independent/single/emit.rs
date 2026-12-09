use super::{Entry, Reads, Selected, Statistics};
pub(in super::super) fn emit(
    output: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    additional: Vec<Selected>,
    reads: &Reads,
    stats: &Statistics,
) {
    for Selected {
        index,
        repair_cycle,
    } in additional
    {
        let seq = &contigs[index];
        eprintln!(
            "IVANKA_INDEPENDENT_CONDITIONED_PAIR component={index} len={}",
            seq.len()
        );
        let reopen = repair_cycle || super::super::super::super::circle::cyclic(seq);
        if let Some(repaired) = reopen
            .then(|| {
                super::super::super::super::output::repair_secondary(
                    index,
                    seq,
                    &stats.depth[index],
                    reads,
                )
            })
            .flatten()
        {
            output.push(repaired);
            continue;
        }
        let trimmed = super::super::super::super::output::trimmed_slice(seq, reads);
        output.push((
            format!(">ivanka_{} len={}", index + 1, trimmed.len()),
            trimmed.to_vec(),
        ));
    }
}
