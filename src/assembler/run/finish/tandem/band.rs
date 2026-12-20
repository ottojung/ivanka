use super::FastMap;

/// Same-strand word pairs at least `min_offset` apart, grouped by offset band.
pub(super) fn pairs<'a>(
    occurrences: impl Iterator<Item = &'a Vec<u32>>,
    max_occurrences: usize,
    min_offset: u32,
    band: u32,
) -> FastMap<u32, Vec<(u32, u32)>> {
    let mut bands: FastMap<u32, Vec<(u32, u32)>> = FastMap::default();
    for occ in occurrences.filter(|o| o.len() <= max_occurrences) {
        for (a, &q) in occ.iter().enumerate() {
            for &p in &occ[a + 1..] {
                if p - q >= min_offset {
                    bands.entry((p - q) / band).or_default().push((q, p));
                }
            }
        }
    }
    bands
}

/// The band (merged with its next one, so an offset near a band edge is not
/// split) holding the most pairs, lowest band first on ties. Returns the first
/// and last word of the first copy and the first word of the second copy.
pub(super) fn best(
    bands: &FastMap<u32, Vec<(u32, u32)>>,
    min_hits: usize,
) -> Option<(u32, u32, u32)> {
    let mut keys: Vec<u32> = bands.keys().copied().collect();
    keys.sort_unstable();
    let size = |b: &u32| bands[b].len() + bands.get(&(b + 1)).map_or(0, Vec::len);
    let mut best: Option<(usize, u32)> = None;
    for b in keys {
        let n = size(&b);
        if best.is_none_or(|(m, _)| n > m) {
            best = Some((n, b));
        }
    }
    let (n, b) = best?;
    if n < min_hits {
        return None;
    }
    let hits = bands[&b]
        .iter()
        .chain(bands.get(&(b + 1)).into_iter().flatten());
    hits.fold(None, |acc, &(q, p)| match acc {
        None => Some((q, q, p)),
        Some((lo, hi, first)) => Some((lo.min(q), hi.max(q), first.min(p))),
    })
}
