use super::K;

/// Sampled k-mer walk reporting each k-mer, its offset in the read and
/// whether the forward representation was the canonical one. This is the
/// same walk as the ordinary seed count; the ordinary path ignores the
/// extra fields.
pub(super) fn visit_positioned(read: &[u8], mut emit: impl FnMut(u64, usize, bool)) {
    let (mut f, mut r, mut valid) = (0u64, 0u64, 0usize);
    for (i, &b) in read.iter().enumerate() {
        let d = match b {
            b'A' => 0,
            b'C' => 1,
            b'G' => 2,
            b'T' => 3,
            _ => {
                f = 0;
                r = 0;
                valid = 0;
                continue;
            }
        };
        f = ((f << 2) & ((1u64 << 62) - 1)) | d;
        r = (r >> 2) | ((3 - d) << 60);
        valid += 1;
        if valid >= K && (i + 1 - K).is_multiple_of(3) {
            emit(f.min(r), i + 1 - K, f <= r);
        }
    }
}

pub(super) fn visit(read: &[u8], mut emit: impl FnMut(u64)) {
    visit_positioned(read, |k, _, _| emit(k));
}
