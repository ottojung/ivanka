const MIN_FRAGMENTS: usize = 2;
const MIN_RATIO: usize = 2;

/// Extend while the leading base is shared by at least two distinct fragments
/// and outnumbers every alternative by `MIN_RATIO`.
pub(super) fn extend(suffixes: &[&[u8]], ids: &[u32], max: usize) -> Vec<u8> {
    let bases = [b'A', b'C', b'G', b'T'];
    let mut unique = std::collections::HashSet::new();
    let mut remaining: Vec<&[u8]> = suffixes
        .iter()
        .zip(ids)
        .filter(|(_, id)| unique.insert(**id))
        .map(|(suffix, _)| *suffix)
        .collect();
    let mut out = Vec::new();
    for i in 0..max {
        let mut counts = [0usize; 4];
        for suffix in &remaining {
            if let Some(j) = suffix
                .get(i)
                .and_then(|base| bases.iter().position(|x| x == base))
            {
                counts[j] += 1;
            }
        }
        let mut sorted = counts;
        sorted.sort_unstable_by(|a, b| b.cmp(a));
        if sorted[0] < MIN_FRAGMENTS || sorted[0] < MIN_RATIO * sorted[1] {
            break;
        }
        let base = bases[counts.iter().position(|n| *n == sorted[0]).unwrap()];
        out.push(base);
        remaining.retain(|suffix| suffix.get(i) == Some(&base));
    }
    out
}
