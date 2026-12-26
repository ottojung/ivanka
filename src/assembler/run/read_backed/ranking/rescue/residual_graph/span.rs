//! A path that walks once around the genome and on past its own start (the
//! terminal repeat that joins both ends of HIV makes the graph a cycle) is one
//! genome long, whatever its raw length. The stretch past the start may come
//! from another strain, so it is found by words shared at one offset rather
//! than by an exact repeat. Length tests compare that span.
use std::collections::HashMap;

const WORD: usize = 15;
const HEAD: usize = 1000;
const MIN_PERIOD: usize = 2500;
const BAND: usize = 100;
/// Words of the first `HEAD` bases that must recur at one offset.
const MIN_SHARED: usize = 200;

pub(super) fn span(seq: &[u8]) -> usize {
    if seq.len() < MIN_PERIOD + WORD {
        return seq.len();
    }
    let mut at: HashMap<&[u8], Vec<usize>> = HashMap::new();
    for j in MIN_PERIOD..=seq.len() - WORD {
        at.entry(&seq[j..j + WORD]).or_default().push(j);
    }
    let mut bands: HashMap<usize, usize> = HashMap::new();
    for i in 0..HEAD.min(seq.len() - WORD + 1) {
        for &j in at.get(&seq[i..i + WORD]).into_iter().flatten().take(4) {
            *bands.entry((j - i) / BAND).or_default() += 1;
        }
    }
    let best = bands
        .into_iter()
        .max_by_key(|&(band, n)| (n, std::cmp::Reverse(band)));
    match best {
        // Two homologous strains side by side read on by a whole genome; a
        // walk past the start reads on by less than half of one.
        Some((band, n)) if n >= MIN_SHARED => {
            let period = band * BAND + BAND / 2;
            if (seq.len() - period.min(seq.len())) * 2 <= period {
                period
            } else {
                seq.len()
            }
        }
        _ => seq.len(),
    }
}

/// Lengths within 20% of each other, measured as spans.
pub(super) fn comparable(a: &[u8], b: &[u8]) -> bool {
    let (x, y) = (span(a), span(b));
    x.min(y) * 5 >= x.max(y) * 4
}

#[cfg(test)]
mod tests;
