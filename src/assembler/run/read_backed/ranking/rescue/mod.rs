use super::{
    encode,
    independent::{cost_rows, masks, relaxed_masks, wide_masks, CostRow},
    index, rc, rolling_canonical_kmers, scoring, Entry, Reads, K,
};
mod collinear;
mod residual_graph;
mod search;
mod split_rescue;
mod support;

pub(in super::super) fn recover(output: &mut Vec<Entry>, pool: Vec<Vec<u8>>, reads: &Reads) {
    if output.len() != 1 || pool.len() < 2 || output[0].1.len() < 500 {
        return;
    }
    let mut seqs = vec![output[0].1.clone()];
    seqs.extend(pool.into_iter().filter(|s| s != &output[0].1));
    let hits = index::build(&seqs);
    let stats = scoring::count(&seqs, reads, &hits);
    let eligible: Vec<_> = seqs
        .iter()
        .enumerate()
        .map(|(i, s)| i == 0 || stats.coverage[i] * 100 >= (s.len() - K + 1) * 95)
        .collect();
    drop(stats);
    drop(hits);
    let pairs = masks(&seqs, reads, &eligible, None);
    let Some((a, b)) = search::choose(&seqs, &eligible, &pairs)
        .map(|chosen| collinear::refine(&seqs, reads, &eligible, &pairs, chosen))
        .or_else(|| split_rescue::choose(&seqs, reads, &eligible))
        .or_else(|| collinear::choose(&seqs, reads, &eligible, &pairs))
    else {
        residual_graph::recover(output, &seqs, reads, &eligible, &pairs);
        return;
    };
    eprintln!("IVANKA_RESERVOIR_PAIR components={a},{b}");
    let entry = |i: usize| {
        if i == 0 {
            output[0].clone()
        } else {
            let t = super::super::output::trimmed_slice(&seqs[i], reads);
            (
                format!(">ivanka_reservoir_{} len={}", i, t.len()),
                t.to_vec(),
            )
        }
    };
    *output = vec![entry(a), entry(b)];
}
