use super::Reads;

/// Per-position coverage and mismatches of every placed original mate.
pub(super) fn tally(seq: &[u8], reads: &Reads) -> (Vec<u32>, Vec<u32>) {
    let mut coverage = vec![0u32; seq.len()];
    let mut mismatch = vec![0u32; seq.len()];
    let pairs = super::mapped_pairs(seq, reads);
    for (left, ls, right, rs) in pairs {
        for (read, off) in [(left, ls), (right, rs)] {
            for (i, base) in read.iter().enumerate() {
                let p = off + i;
                if p < seq.len() {
                    coverage[p] += 1;
                    mismatch[p] += u32::from(*base != seq[p]);
                }
            }
        }
    }
    (coverage, mismatch)
}
