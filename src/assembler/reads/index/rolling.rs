use super::{base, encode, INDEX_STEP, K};

// Move an indexed 31-mer forward by one 12-base sampling step.
pub(super) fn rolling_index(seq: &[u8], pos: usize, prior: Option<u64>) -> Option<u64> {
    let Some(mut code) = prior else {
        return encode(&seq[pos..pos + K]);
    };
    for &b in &seq[pos + K - INDEX_STEP..pos + K] {
        let digit = base(b);
        if digit > 3 {
            return None;
        }
        code = ((code << 2) & ((1u64 << (2 * K)) - 1)) | u64::from(digit);
    }
    Some(code)
}
