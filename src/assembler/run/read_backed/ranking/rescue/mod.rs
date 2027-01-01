use super::{
    encode,
    independent::{cost_rows, masks, relaxed_masks, wide_masks, CostRow},
    index, rc, rolling_canonical_kmers, scoring, Entry, Reads, K,
};
mod collinear;
mod limits;
#[cfg(feature = "haplotype-owner-exchange")]
mod owner;
mod pair;
mod residual_graph;
mod search;
mod split_rescue;
mod support;

pub(in super::super) fn recover(output: &mut Vec<Entry>, pool: Vec<Vec<u8>>, reads: &Reads) {
    if !limits::worth_rescuing(
        output.len(),
        pool.len(),
        output.first().map_or(0, |o| o.1.len()),
    ) {
        return;
    }
    let mut seqs = vec![output[0].1.clone()];
    seqs.extend(pool.into_iter().filter(|s| s != &output[0].1));
    let hits = index::build(&seqs);
    let stats = scoring::count(&seqs, reads, &hits);
    let eligible: Vec<_> = seqs
        .iter()
        .enumerate()
        .map(|(i, s)| i == 0 || limits::covered(s.len(), stats.coverage[i]))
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
    pair::emit(output, &seqs, a, b);
    drop(stats);
    drop(hits);
}
