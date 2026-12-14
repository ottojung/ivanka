use super::count_unexplained;

// Zero means every original pair contained in the candidate is contained in
// one retained path; a unique pair would be lost by consolidation.
pub(super) fn explained(seq: &[u8], retained: &[Vec<u8>], reads: &[Vec<u8>]) -> bool {
    count_unexplained(seq, retained, reads) == 0
}
