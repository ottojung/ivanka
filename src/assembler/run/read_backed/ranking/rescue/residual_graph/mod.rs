//! Last-resort residual path discovery, using only original read edges and
//! homologous intervals of independently assembled paths. Never use truth.
use super::{encode, masks, rc, support, wide_masks, Entry, Reads};
mod admission;
mod anchors;
mod graph;
mod paths;
mod select;
mod span;

pub(super) fn recover(
    output: &mut Vec<Entry>,
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    pairs: &[u16],
) {
    let (seqs, pairs) =
        &span::cut(seqs, reads, eligible).unwrap_or_else(|| (seqs.to_vec(), pairs.to_vec()));
    let Some((alt, scaffolds)) = admission::choose(seqs, eligible, pairs) else { eprintln!("IVANKA_RG stop=admission lens={:?}", seqs.iter().map(Vec::len).collect::<Vec<_>>());
        return;
    };
    let Some(graph) = graph::build(reads) else {
        return;
    };
    let candidates = paths::generate(&graph, seqs, alt, &scaffolds);
    if candidates.is_empty() { eprintln!("IVANKA_RG stop=paths alt={alt} scaffolds={scaffolds:?} lens={:?}", seqs.iter().map(Vec::len).collect::<Vec<_>>());
        return;
    }
    drop(graph);
    let mut all: Vec<&[u8]> = seqs.iter().map(Vec::as_slice).collect();
    all.extend(candidates.iter().map(|c| c.seq.as_slice()));
    let mut allowed = eligible.to_vec();
    allowed.resize(all.len(), true);
    let masks = wide_masks(&all, reads, &allowed);
    let Some((a, b)) = select::choose(&all, &candidates, &masks) else {
        return;
    };
    let primary = if a == 0 && seqs[0] == output[0].1 {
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
