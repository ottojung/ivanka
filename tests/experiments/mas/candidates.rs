use super::locus::unique_locus;
use super::seq::rc;
use super::types::Params;
use std::collections::HashSet;

/// One extension suffix per witness, with its pair record and mate locus.
pub(crate) struct Candidate {
    pub(crate) pair: usize,
    pub(crate) anchor: usize,
    pub(crate) suffix: Vec<u8>,
}

/// A pair qualifies only when one mate has a unique exact locus in the
/// contig and the other mate overlaps the contig end exactly. Under anchor
/// dedup only the first qualifying witness per distinct mate locus is
/// kept, so PCR copies of one molecule contribute one candidate, not
/// many, and a non-qualifying record cannot consume a locus.
pub(crate) fn candidates(
    seq: &[u8],
    pairs: &[(Vec<u8>, Vec<u8>)],
    params: &Params,
) -> Vec<Candidate> {
    let mut out = Vec::new();
    let mut anchors = HashSet::new();
    for (pair, (a, b)) in pairs.iter().enumerate() {
        for (mate, other) in [(a, b), (b, a)] {
            let Some(anchor) = unique_locus(seq, mate, params) else {
                continue;
            };
            let Some(suffix) = extending_suffix(seq, other, params.min_overlap) else {
                continue;
            };
            if params.dedup == super::seq::Dedup::Anchor && !anchors.insert(anchor) {
                break;
            }
            out.push(Candidate {
                pair,
                anchor,
                suffix,
            });
            break;
        }
    }
    out
}

/// The longest exact suffix/prefix overlap leaving an extending suffix.
fn extending_suffix(seq: &[u8], read: &[u8], min_overlap: usize) -> Option<Vec<u8>> {
    let mut best: Option<(usize, Vec<u8>)> = None;
    for oriented in [read.to_vec(), rc(read)] {
        let mut o = seq.len().min(oriented.len());
        while o >= min_overlap && seq[seq.len() - o..] != oriented[..o] {
            o -= 1;
        }
        if o >= min_overlap && o < oriented.len() && best.as_ref().is_none_or(|(b, _)| o > *b) {
            best = Some((o, oriented[o..].to_vec()));
        }
    }
    best.map(|(_, suffix)| suffix)
}
