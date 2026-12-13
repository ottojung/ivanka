use super::{
    encode,
    independent::{cost_rows, masks, relaxed_masks, wide_masks, CostRow},
    index, rc, rolling_canonical_kmers, scoring, Entry, Reads, K,
};
mod alternatives;
mod collinear;
mod pair;
mod residual_graph;
mod search;
mod split_rescue;
mod support;

pub(super) use alternatives::append as append_alternatives;

pub(in super::super) fn recover(
    output: &mut Vec<Entry>,
    pool: &[Vec<u8>],
    reads: &Reads,
    max: usize,
) {
    if output.len() != 1 || pool.len() < 2 || output[0].1.len() < 500 {
        return;
    }
    let mut seqs = vec![output[0].1.clone()];
    seqs.extend(pool.iter().filter(|s| *s != &output[0].1).cloned());
    let hits = index::build(&seqs);
    let stats = scoring::count(&seqs, reads, &hits);
    let eligible: Vec<_> = seqs
        .iter()
        .enumerate()
        .map(|(i, s)| i == 0 || stats.coverage[i] * 100 >= (s.len() - K + 1) * 95)
        .collect();
    let pairs = masks(&seqs, reads, &eligible, None);
    let Some((a, b)) = search::choose(&seqs, &eligible, &pairs)
        .map(|chosen| collinear::refine(&seqs, reads, &eligible, &pairs, chosen))
        .or_else(|| split_rescue::choose(&seqs, reads, &eligible))
        .or_else(|| collinear::choose(&seqs, reads, &eligible, &pairs))
    else {
        residual_graph::recover(output, &seqs, reads, &eligible, &pairs);
        return;
    };
    pair::emit(output, &seqs, &stats.pairs, a, b, max);
    drop(stats);
    drop(hits);
}
