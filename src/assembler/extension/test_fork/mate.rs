/// Two haplotypes of one genome: h1 is h0 with a substitution at every
/// `spacing`-th position (jittered deterministically), so positions stay
/// directly comparable. Returns the shared coordinate of every difference.
pub(super) fn haplotypes(len: usize, spacing: usize) -> (Vec<u8>, Vec<u8>, Vec<usize>) {
    let mut x = 0x2545F4914F6CDD1D_u64;
    let mut h0 = Vec::with_capacity(len);
    for _ in 0..len {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        h0.push(b"ACGT"[(x & 3) as usize]);
    }
    let mut h1 = h0.clone();
    let mut sites = Vec::new();
    for site in (spacing / 2..len.saturating_sub(64)).step_by(spacing) {
        h1[site] = if h0[site] == b'A' { b'C' } else { b'A' };
        sites.push(site);
    }
    (h0, h1, sites)
}
