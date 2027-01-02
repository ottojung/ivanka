use super::{encode, Hits, Key, K};

fn reverse_complement(mut code: Key) -> Key {
    let mut reverse = 0u64;
    for _ in 0..K {
        reverse = (reverse << 2) | (3 - (code & 3));
        code >>= 2;
    }
    reverse
}

/// Repeats with more than eight placements within a candidate cannot
/// anchor that candidate. Sharing a key across alternative paths is not
/// positional ambiguity within any individual path. Keep such evidence
/// for per-path comparison; this does not allocate pairs to paths.
pub(crate) fn build(contigs: &[Vec<u8>]) -> Hits {
    let mut index = Hits::default();
    for (candidate, sequence) in contigs.iter().enumerate() {
        for (position, window) in sequence.windows(K).enumerate() {
            let Some(key) = encode(window) else {
                continue;
            };
            index.entry(key).or_default().push((candidate, position));
            index
                .entry(reverse_complement(key))
                .or_default()
                .push((candidate, position));
        }
    }
    index.retain(|_, loci| super::cap::retain_local(loci));
    index
}
