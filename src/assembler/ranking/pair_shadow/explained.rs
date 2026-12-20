use super::cover::Cover;

// A candidate that contains at least one original read pair and leaves every
// contained pair explained by the retained contigs adds no independent read
// evidence. A contained pair with a mate outside the retained set witnesses a
// distinct haplotype and keeps the candidate. Absence of reads is not evidence
// of redundancy, so it fails open.
pub(crate) fn explained(seq: &[u8], retained: &[Vec<u8>], read_seqs: &[Vec<u8>]) -> bool {
    if read_seqs.is_empty() {
        return false;
    }
    let candidate = Cover::new(std::iter::once(seq));
    let kept = Cover::new(retained.iter().map(Vec::as_slice));
    let mut covered = 0usize;
    for pair in read_seqs.chunks_exact(4) {
        let in_candidate =
            |at: usize| candidate.contains(&pair[at]) || candidate.contains(&pair[at + 1]);
        if !(in_candidate(0) && in_candidate(2)) {
            continue;
        }
        covered += 1;
        let in_kept = |at: usize| kept.contains(&pair[at]) || kept.contains(&pair[at + 1]);
        if !in_kept(0) || !in_kept(2) {
            return false;
        }
    }
    covered > 0
}
