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
    let mut offsets: Vec<usize> = Vec::new();
    for i in (0..read.len().saturating_sub(A - 1)).step_by(A) {
        for &(hit, pos) in index.get(&read[i..i + A]).map(Vec::as_slice).unwrap_or(&[]) {
            if hit == c && pos >= i && !offsets.contains(&(pos - i)) {
                offsets.push(pos - i);
            }
        }
    }
    for (k, &left) in offsets.iter().enumerate() {
        let mut value = emit(seq, read, left);
        for &right in offsets[k + 1..].iter().filter(|r| r.abs_diff(left) <= 30) {
            value = value.max(super::indel::split(seq, read, left, right));
        }
        if value - POSITIONS > best.0 {
            best = (value - POSITIONS, Some(left));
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
    read.iter()
        .enumerate()
        .map(|(j, &b)| emit_base(seq.get(start + j), b))
        .sum()
}

pub(super) fn emit_base(contig: Option<&u8>, base: u8) -> f64 {
    match contig {
        Some(&s) if s == base => (1.0 - ERROR).ln(),
        Some(_) => (ERROR / 3.0).ln(),
        None => 0.25f64.ln(),
    }
}
