use super::{HashMap, SeedCounts, K, SOLID};
mod sketch;
mod solid;
mod thin;
mod whole;
use sketch::Sketch;
pub(super) use whole::collect;

fn visit(read: &[u8], mut emit: impl FnMut(u64)) {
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
            emit(f.min(r));
        }
    }
}

pub(crate) fn count_sampled_seed_kmers(read: &[u8], counts: &mut HashMap<u64, u32>) {
    visit(read, |k| *counts.entry(k).or_insert(0) += 1);
}

fn sampled(seqs: &[Vec<u8>]) -> impl Iterator<Item = &[u8]> {
    seqs.chunks_exact(4)
        .take(50000)
        .flat_map(|p| [p[0].as_slice(), p[2].as_slice()])
}

#[cfg(test)]
mod tests;
#[cfg(test)]
mod thin_tests;
