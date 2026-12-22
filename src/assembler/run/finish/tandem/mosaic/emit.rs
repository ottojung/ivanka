use super::choose::Junction;
use super::rolling_canonical_kmers;
use std::collections::HashSet;

const MIN_PRODUCT: usize = 500;
const DUPLICATE: usize = 95;

/// Both crossover products of the chosen junction, gated like any novel
/// append: a product sharing 95% of its 31-mers with an emitted contig adds
/// no represented sequence. Existing records are never removed or edited.
pub(super) fn products(
    records: &[(String, Vec<u8>)],
    junction: Junction,
    max: usize,
) -> Vec<(String, Vec<u8>)> {
    let chain = junction.chain;
    let first = &records[junction.a].1;
    let second = &records[junction.b].1;
    let candidates = if chain.reverse {
        let cut = second.len() - chain.b1;
        [
            [&first[..chain.a1], &second[..cut]].concat(),
            [&second[cut..], &first[chain.a1..]].concat(),
        ]
    } else {
        [
            [&first[..chain.a1], &second[chain.b1..]].concat(),
            [&second[..chain.b1], &first[chain.a1..]].concat(),
        ]
    };
    let mut out: Vec<(String, Vec<u8>)> = Vec::new();
    for seq in candidates {
        if seq.len() < MIN_PRODUCT || seen(&seq, records, &out) {
            continue;
        }
        if records.len() + out.len() >= max {
            break;
        }
        out.push((format!("ivanka_mosaic_exchange_{}", out.len() + 1), seq));
    }
    out
}

fn seen(seq: &[u8], records: &[(String, Vec<u8>)], out: &[(String, Vec<u8>)]) -> bool {
    records
        .iter()
        .chain(out.iter())
        .any(|(_, other)| near_copy(seq, other))
}

fn near_copy(seq: &[u8], other: &[u8]) -> bool {
    let known: HashSet<u64> = rolling_canonical_kmers(other).collect();
    let words: Vec<u64> = rolling_canonical_kmers(seq).collect();
    let shared = words.iter().filter(|word| known.contains(word)).count();
    !words.is_empty() && shared * 100 >= words.len() * DUPLICATE
}
