use std::collections::HashSet;

/// A tail shorter than a read adds no usable independent sequence.
pub(super) const MIN_TAIL: usize = 100;

/// Base ranges of `seq` whose canonical k-mers are not represented yet.
///
/// A partially overlapping observed fragment is skipped wholesale by the
/// whole-fragment test, which loses its genuinely novel tail. Each maximal
/// run of unrepresented k-mers is still an exact substring of one supported
/// read-derived fragment, so it can be emitted as an independent sequence
/// without merging or linking anything.
pub(super) fn parts(represented: &HashSet<u64>, seq: &[u8]) -> Vec<(usize, usize)> {
    let mut ranges = Vec::new();
    let mut start = None;
    for (i, kmer) in super::rolling_canonical_kmers(seq).enumerate() {
        if represented.contains(&kmer) {
            if let Some(from) = start.take() {
                ranges.push((from, i + super::K - 1));
            }
        } else if start.is_none() {
            start = Some(i);
        }
    }
    if let Some(from) = start {
        ranges.push((from, seq.len()));
    }
    ranges
}

/// Emit each unrepresented run as an independent exact fragment substring.
pub(super) fn emit(
    output: &mut Vec<(String, Vec<u8>)>,
    represented: &mut HashSet<u64>,
    seq: &[u8],
    observed: usize,
    max: usize,
) -> usize {
    let mut added = 0;
    for (from, to) in parts(represented, seq) {
        if output.len() >= max || to - from < MIN_TAIL {
            break;
        }
        let piece = &seq[from..to];
        super::represent::cover(represented, piece);
        output.push((
            format!(
                ">ivanka_residual_fragment_{} len={} observed_pairs={observed} span={from}-{to}",
                output.len(),
                piece.len()
            ),
            piece.to_vec(),
        ));
        added += 1;
    }
    added
}
