use super::{
    encode,
    independent::{cost_rows, masks, relaxed_masks, wide_masks, CostRow},
    index, rc, rolling_canonical_kmers, scoring, Entry, Reads, K,
};
mod candidate;
mod collinear;
mod purity;
mod residual_graph;
mod search;
mod split_rescue;
mod support;

pub(in super::super) struct Reservoir {
    pub(in super::super) entries: Vec<Entry>,
    pub(in super::super) pure: bool,
}

pub(in super::super) fn recover(
    primary: &Entry,
    pool: Vec<Vec<u8>>,
    reads: &Reads,
) -> Option<Reservoir> {
    let mut seqs = vec![primary.1.clone()];
    seqs.extend(pool.into_iter().filter(|s| s != &primary.1));
    if seqs.len() < 3 || primary.1.len() < 500 {
        return None;
    }
    let hits = index::build(&seqs);
    let stats = scoring::count(&seqs, reads, &hits);
    let eligible: Vec<_> = seqs
        .iter()
        .enumerate()
        .map(|(i, s)| i == 0 || stats.coverage[i] * 100 >= (s.len() - K + 1) * 95)
        .collect();
    drop((stats, hits));
    let pairs = masks(&seqs, reads, &eligible, None);
    let chosen = search::choose(&seqs, &eligible, &pairs)
        .map(|chosen| collinear::refine(&seqs, reads, &eligible, &pairs, chosen))
        .or_else(|| split_rescue::choose(&seqs, reads, &eligible))
        .or_else(|| collinear::choose(&seqs, reads, &eligible, &pairs));
    match chosen {
        Some((a, b)) => {
            let pure = purity::pure_pair(&pairs, a, b);
            Some(candidate::exact(primary, &seqs, a, b, pure))
        }
        None => residual_graph::recover(primary, &seqs, reads, &eligible, &pairs),
    }
}
