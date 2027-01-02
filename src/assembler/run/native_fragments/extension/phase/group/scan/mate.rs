use super::{rolling_canonical_kmers, Combined, Votes};

/// Add one mate's anchors to the dense votes: a k-mer occurrence at read
/// position `i` votes for offset `p - i` forward and `p - (n - 1 - i)` reverse.
pub(super) fn add(
    combined: &Combined,
    votes: &mut Votes,
    kmers: &mut Vec<u64>,
    chunk: &[Vec<u8>],
    mate: usize,
) {
    kmers.clear();
    kmers.extend(rolling_canonical_kmers(&chunk[mate * 2]));
    let n = kmers.len();
    for (i, &k) in kmers.iter().enumerate() {
        for &packed in combined.get(k) {
            let sid = (packed >> 24) as usize;
            let pos = (packed & 0xff_ffff) as i64;
            votes.add(sid, mate, true, pos - i as i64);
            votes.add(sid, mate, false, pos - (n - 1 - i) as i64);
        }
    }
}
