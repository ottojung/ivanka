//! Put read pairs in an order fixed by their content, not by the file.
//!
//! Several stages bound their work to the first N pairs (seed counting,
//! candidate scoring, rescue). Over a file sorted by strain or position the
//! first N pairs are not a sample at all, so the same reads in another order
//! gave another assembly. Sorting pairs by a fixed content hash makes every
//! such prefix a deterministic pseudo-random subsample and makes the whole
//! run independent of input order. Identical pairs tie and are interchangeable.

const OFFSET: u64 = 0x1234_5678_9abc_def1;
const PRIME: u64 = 0x0000_0100_0000_01b3;

fn mix(mut h: u64) -> u64 {
    h ^= h >> 33;
    h = h.wrapping_mul(0xff51_afd7_ed55_8ccd);
    h ^ (h >> 33)
}

fn key(pair: &[Option<Vec<u8>>]) -> u64 {
    let mut h = OFFSET;
    for read in [&pair[0], &pair[2]] {
        for &b in read.as_deref().unwrap_or_default().iter().chain([&b'|']) {
            h = (h ^ u64::from(b)).wrapping_mul(PRIME);
        }
    }
    mix(h)
}

fn at(slots: &[Option<Vec<u8>>], pair: usize, read: usize) -> &[u8] {
    slots[4 * pair + read].as_deref().unwrap_or_default()
}

/// Reorder whole oriented pairs (R1, rc R1, R2, rc R2) by content.
pub(super) fn order(seqs: Vec<Vec<u8>>) -> Vec<Vec<u8>> {
    let mut slots: Vec<Option<Vec<u8>>> = seqs.into_iter().map(Some).collect();
    let mut keys: Vec<(u64, usize)> = slots
        .chunks_exact(4)
        .enumerate()
        .map(|(i, p)| (key(p), i))
        .collect();
    keys.sort_unstable_by(|&(a, i), &(b, j)| {
        let mates = |p: usize| (at(&slots, p, 0), at(&slots, p, 2));
        a.cmp(&b).then_with(|| mates(i).cmp(&mates(j)))
    });
    keys.iter()
        .flat_map(|&(_, i)| (0..4).map(move |j| 4 * i + j))
        .map(|k| slots[k].take().unwrap_or_default())
        .collect()
}

/// The pinned audit schema documents a file-order prefix sample, so an audit
/// run keeps file order; every assembly run uses content order.
pub(super) fn for_assembly(seqs: Vec<Vec<u8>>, audit: bool) -> Vec<Vec<u8>> {
    if audit {
        seqs
    } else {
        order(seqs)
    }
}

#[cfg(test)]
mod tests;
