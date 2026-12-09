use super::breakpoints;
use super::pairs;
use super::score;
use super::Reads;

/// Minimum length of any piece a split may produce, or of a judged contig.
pub(super) const MIN_PIECE: usize = 500;

/// Split one assembled sequence at every armed discordant junction.
/// Pieces are exact substrings; no base is invented or dropped.
pub(super) fn pieces(seq: &[u8], reads: &Reads) -> Vec<Vec<u8>> {
    if seq.len() < 2 * MIN_PIECE {
        return vec![seq.to_vec()];
    }
    let mapped = pairs::mapped(seq, reads);
    let mut cuts: Vec<usize> = Vec::new();
    for j in breakpoints::candidates(seq, &mapped) {
        let apart = cuts.last().is_none_or(|&c| j - c >= MIN_PIECE);
        let size_ok = j >= MIN_PIECE && seq.len() - j >= MIN_PIECE && apart;
        if size_ok && score::discordant(&score::profile(seq, j, &mapped)) {
            cuts.push(j);
        }
    }
    if !cuts.is_empty() {
        eprintln!("IVANKA_PHASE_SPLIT {} {}", seq.len(), cuts.len());
    }
    let (mut out, mut start) = (Vec::with_capacity(cuts.len() + 1), 0);
    for cut in cuts.into_iter().chain([seq.len()]) {
        out.push(seq[start..cut].to_vec());
        start = cut;
    }
    out
}
