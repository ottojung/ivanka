use super::breakpoints;
use super::group;
use super::map::Pair;
use super::score;
use super::Reads;

/// Minimum length of any piece a split may produce, or of a judged contig.
pub(super) const MIN_PIECE: usize = 500;

/// Split every judged sequence at its armed discordant junctions. Pieces are
/// exact substrings; no base is invented or dropped. Sequences shorter than
/// two pieces are returned whole without a read scan.
pub(super) fn pieces(seqs: &[&[u8]], reads: &Reads) -> Vec<Vec<Vec<u8>>> {
    let keep = |s: &&[u8]| s.len() >= 2 * MIN_PIECE;
    let judged: Vec<&[u8]> = seqs.iter().copied().filter(keep).collect();
    let mut mapped = group::mapped_many(&judged, reads).into_iter();
    seqs.iter()
        .map(|seq| {
            if seq.len() < 2 * MIN_PIECE {
                return vec![seq.to_vec()];
            }
            cut(
                seq,
                &mapped.next().expect("one mapped list per judged sequence"),
            )
        })
        .collect()
}

/// Cut at every armed discordant junction, keeping every piece at least
/// `MIN_PIECE` long and separated from the previous cut.
fn cut(seq: &[u8], mapped: &[Pair<'_>]) -> Vec<Vec<u8>> {
    let mut cuts: Vec<usize> = Vec::new();
    for j in breakpoints::candidates(seq, mapped) {
        let apart = cuts.last().is_none_or(|&c| j - c >= MIN_PIECE);
        let size_ok = j >= MIN_PIECE && seq.len() - j >= MIN_PIECE && apart;
        if size_ok && score::discordant(&score::profile(seq, j, mapped)) {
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
