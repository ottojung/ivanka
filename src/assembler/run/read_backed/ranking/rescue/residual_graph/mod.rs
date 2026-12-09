//! Last-resort residual path discovery, using only original read edges and
//! homologous intervals of independently assembled paths. Never use truth.
use super::{encode, rc, support, wide_masks, Entry, Reads, Reservoir};
mod admission;
mod anchors;
mod graph;
mod paths;
mod select;

pub(super) fn recover(
    primary_entry: &Entry,
    seqs: &[Vec<u8>],
    reads: &Reads,
    eligible: &[bool],
    pairs: &[u16],
) -> Option<Reservoir> {
    let (alt, scaffolds) = admission::choose(seqs, eligible, pairs)?;
    let graph = graph::build(reads)?;
    let candidates = paths::generate(&graph, seqs, alt, &scaffolds);
    if candidates.is_empty() {
        return None;
    }
    drop(graph);
    let mut all: Vec<&[u8]> = seqs.iter().map(Vec::as_slice).collect();
    all.extend(candidates.iter().map(|c| c.seq.as_slice()));
    let mut allowed = eligible.to_vec();
    allowed.resize(all.len(), true);
    let masks = wide_masks(&all, reads, &allowed);
    let (a, b) = select::choose(&all, &candidates, &masks)?;
    if !super::purity::pure_pair(&masks, a, b) {
        return None;
    }
    let primary = if a == 0 {
        primary_entry.clone()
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
    Some(Reservoir {
        entries: vec![primary, secondary],
        pure: true,
    })
}
