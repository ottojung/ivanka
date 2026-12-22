use super::{encode, rc, support, wide_masks, Entry, Reads};
mod admission;
mod anchors;
mod graph;
mod paths;
mod retry;
mod select;

pub(super) fn recover(
    output: &mut Vec<Entry>,
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    pairs: &[u16],
) {
    #[cfg(feature = "residual-alt-retry-experiment")]
    eprintln!("IVANKA_RESIDUAL_GRAPH entered");
    let Some((alts, scaffolds)) = admission::choose(seqs, eligible, pairs) else {
        return;
    };
    #[cfg(feature = "residual-alt-retry-experiment")]
    eprintln!("IVANKA_RESIDUAL_GRAPH alts={}", alts.len());
    let Some(graph) = graph::build(reads) else {
        return;
    };
    let Some((candidates, a, b)) = retry::recover(graph, seqs, reads, eligible, &alts, &scaffolds)
    else {
        return;
    };
    let mut all: Vec<&[u8]> = seqs.iter().map(Vec::as_slice).collect();
    all.extend(candidates.iter().map(|c| c.seq.as_slice()));
    let primary = if a == 0 {
        output[0].clone()
    } else {
        (
            format!(">ivanka_residual_primary_{} len={}", a, all[a].len()),
            all[a].to_vec(),
        )
    };
    let secondary = (
        format!(">ivanka_residual_graph len={}", all[b].len()),
        all[b].to_vec(),
    );
    eprintln!("IVANKA_RESIDUAL_GRAPH components={a},{b}");
    *output = vec![primary, secondary];
}
