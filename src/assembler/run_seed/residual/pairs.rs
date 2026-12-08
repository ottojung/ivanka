use super::explained::Filter;
use super::Reads;

/// Drop a pair only when both mates are explained. Reads are stored as
/// [mate1, rc(mate1), mate2, rc(mate2)] for each original pair, so a kept
/// pair copies its four entries unchanged.
pub(super) fn residual(reads: &Reads, filter: &Filter) -> Vec<Vec<u8>> {
    let mut kept = Vec::new();
    for pair in reads.seqs.chunks_exact(4) {
        if filter.contains(&pair[0]) && filter.contains(&pair[2]) {
            continue;
        }
        kept.extend_from_slice(pair);
    }
    kept
}
