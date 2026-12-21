use super::Reads;

/// Overhanging reads at `sequence`'s end, extended by unanimous consensus.
pub(super) fn terminal(sequence: &[u8], reads: &Reads, max: usize) -> Vec<u8> {
    let hits = reads.cached_overhangs(sequence);
    let (suffixes, ids) = reads.overhang_view(&hits);
    super::consensus::extend(&suffixes, &ids, max)
}
