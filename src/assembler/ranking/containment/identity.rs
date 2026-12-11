/// At most one mismatch in twenty aligned bases.
const MISMATCH_DIVISOR: usize = 20;
/// Isolated substitutions are expected; a longer gap means a shifted path.
const MAX_MISMATCH_RUN: usize = 3;

pub(super) fn near_identical(a: &[u8], b: &[u8]) -> bool {
    let mut mismatches = 0;
    let mut run = 0;
    for (x, y) in a.iter().zip(b) {
        if x == y {
            run = 0;
        } else {
            mismatches += 1;
            run += 1;
            if run > MAX_MISMATCH_RUN {
                return false;
            }
        }
    }
    mismatches * MISMATCH_DIVISOR <= a.len()
}
