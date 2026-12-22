/// Streams `(start, code)` for every window of `K` consecutive unambiguous
/// bases, where `code` is the exact two-bit encoding of that window.
///
/// The encoding is injective on unambiguous windows, so a code identifies the
/// same k-mer as its byte slice. An ambiguous base resets the running code:
/// no emitted window spans it.
pub(crate) fn rolling_codes(seq: &[u8]) -> impl Iterator<Item = (usize, u64)> + '_ {
    let mask = (1u64 << (2 * super::K)) - 1;
    let (mut code, mut valid) = (0u64, 0usize);
    seq.iter().enumerate().filter_map(move |(i, &base)| {
        let digit = match base {
            b'A' => 0u64,
            b'C' => 1,
            b'G' => 2,
            b'T' => 3,
            _ => {
                code = 0;
                valid = 0;
                return None;
            }
        };
        code = ((code << 2) & mask) | digit;
        valid += 1;
        (valid >= super::K).then_some((i + 1 - super::K, code))
    })
}
