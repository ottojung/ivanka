use std::collections::HashMap;

/// Anchor length for placing reads.
pub(super) const A: usize = 21;
/// Log of the start positions every contig offers a read. One constant for
/// all contigs, so a contig contained in another gains nothing by being
/// shorter.
const POSITIONS: f64 = 9.21;

pub(super) type Index<'a> = HashMap<&'a [u8], Vec<(usize, usize)>>;

/// Best ungapped placement of `read` on contig `c` (forward strand), with
/// bases off the contig end emitted as noise; noise when it does not anchor.
pub(super) fn best(index: &Index, c: usize, seq: &[u8], read: &[u8]) -> (f64, Option<usize>) {
    let mut best = (noise(read) - POSITIONS, None);
    for i in (0..read.len().saturating_sub(A - 1)).step_by(A) {
        for &(hit, pos) in index.get(&read[i..i + A]).map(Vec::as_slice).unwrap_or(&[]) {
            if hit != c || pos < i {
                continue;
            }
            let value = emit(seq, read, pos - i) - POSITIONS;
            if value > best.0 {
                best = (value, Some(pos - i));
            }
        }
    }
    best
}

/// Per-base substitution rate of the read model.
const ERROR: f64 = 0.01;

/// Every base uniform.
pub(super) fn noise(read: &[u8]) -> f64 {
    read.len() as f64 * 0.25f64.ln()
}

/// Ungapped emission of `read` from `seq` starting at `start`; bases past
/// the contig end are noise.
pub(super) fn emit(seq: &[u8], read: &[u8], start: usize) -> f64 {
    let (hit, miss) = ((1.0 - ERROR).ln(), (ERROR / 3.0).ln());
    read.iter()
        .enumerate()
        .map(|(j, &b)| match seq.get(start + j) {
            Some(&s) if s == b => hit,
            Some(_) => miss,
            None => 0.25f64.ln(),
        })
        .sum()
}
