use super::{choose, emit};

/// Exchange segments between the best-scoring contig pair at its best
/// exact-match junction. Returns every record (originals first, unchanged)
/// plus the number of appended crossover products.
pub(crate) fn recombine(
    records: Vec<(String, Vec<u8>)>,
    max: usize,
) -> (Vec<(String, Vec<u8>, bool)>, usize) {
    let mut out: Vec<(String, Vec<u8>, bool)> = records
        .iter()
        .map(|(id, seq)| (id.clone(), seq.clone(), false))
        .collect();
    let Some(junction) = choose::choose(&records) else {
        return (out, 0);
    };
    let products = emit::products(&records, junction, max);
    for (id, seq) in &products {
        eprintln!(
            "IVANKA_MOSAIC_EXCHANGE {id} len={} span={} bspan={} pair={},{} reverse={}",
            seq.len(),
            junction.chain.a1 - junction.chain.a0,
            junction.chain.b1 - junction.chain.b0,
            junction.a,
            junction.b,
            junction.chain.reverse
        );
    }
    let count = products.len();
    out.extend(products.into_iter().map(|(id, seq)| (id, seq, true)));
    (out, count)
}
