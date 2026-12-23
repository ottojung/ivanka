//! Last-resort residual path discovery, using only original read edges and
//! homologous intervals of independently assembled paths. Never use truth.
use super::{encode, rc, support, wide_masks, Entry, Reads};
mod admission;
mod anchors;
mod emit;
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
    let Some((alts, scaffolds)) = admission::ranked(seqs, eligible, pairs) else {
        return;
    };
    let Some(graph) = graph::build(reads) else {
        return;
    };
    let Some((_, (a, b, candidates))) = retry::first_success(&alts, retry::ATTEMPTS, |alt| {
        let candidates = paths::generate(&graph, seqs, alt, &scaffolds);
        if candidates.is_empty() {
            return None;
        }
        let mut all: Vec<&[u8]> = seqs.iter().map(Vec::as_slice).collect();
        all.extend(candidates.iter().map(|c| c.seq.as_slice()));
        let mut allowed = eligible.to_vec();
        allowed.resize(all.len(), true);
        let masks = wide_masks(&all, reads, &allowed);
        select::choose(&all, &candidates, &masks).map(|(a, b)| (a, b, candidates))
    }) else {
        return;
    };
    emit::chosen(output, seqs, &candidates, a, b);
}
