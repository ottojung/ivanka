//! A path that walks once around the genome and on past its own start (the
//! terminal repeat that joins both ends of HIV makes the graph a cycle) is one
//! genome long, whatever its raw length. Length tests compare that span.
const WORD: usize = 256;
const MIN_PERIOD: usize = 2500;
/// The read-on must repeat the start this long and almost exactly; two
/// homologous strains side by side differ by far more than this allows.
const MIN_READ_ON: usize = 1500;

pub(super) fn span(seq: &[u8]) -> usize {
    for start in (0..512).step_by(64) {
        let Some(word) = seq.get(start..start + WORD) else {
            break;
        };
        let end = seq.len().saturating_sub(WORD) + 1;
        let mut hits = (start + MIN_PERIOD..end).filter(|&i| seq[i..i + WORD] == *word);
        if let (Some(i), None) = (hits.next(), hits.next()) {
            let (tail, head) = (&seq[i..], &seq[start..]);
            let differ = tail.iter().zip(head).filter(|(a, b)| a != b).count();
            if tail.len() >= MIN_READ_ON && differ * 200 <= tail.len() {
                return i - start;
            }
        }
    }
    seq.len()
}

/// Lengths within 20% of each other, measured as spans.
pub(super) fn comparable(a: &[u8], b: &[u8]) -> bool {
    let (x, y) = (span(a), span(b));
    x.min(y) * 5 >= x.max(y) * 4
}

#[cfg(test)]
mod tests;
