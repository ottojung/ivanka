use super::mapped_pairs;
use super::Entry;
pub(super) use super::Reads;
mod coverage;
mod junction;
#[cfg(test)]
mod tests;

/// Replace selected phase-mosaic contigs by their two read populations.
/// A junction requires a sharp mismatch spike beside a coverage step,
/// away from the contig ends (see `junction::find`).
pub(in super::super) fn split_phase(entries: &mut Vec<Entry>, reads: &Reads, max: usize) {
    let old = std::mem::take(entries);
    let mut out: Vec<Entry> = Vec::with_capacity(old.len());
    for (header, seq) in old {
        let cut = (out.len() + 1 < max)
            .then(|| junction::find(&seq, reads))
            .flatten();
        let Some(j) = cut else {
            out.push((header, seq));
            continue;
        };
        eprintln!("IVANKA_PHASE_SPIKE {} {}", seq.len(), j);
        for piece in [&seq[..j], &seq[j..]] {
            let header = format!(">ivanka_{} len={}", out.len() + 1, piece.len());
            out.push((header, piece.to_vec()));
        }
    }
    *entries = out;
}
