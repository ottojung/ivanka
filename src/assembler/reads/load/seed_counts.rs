use super::{HashMap, K};
#[cfg(feature = "umi-multimolecule-coordinate-experiment")]
pub(super) mod coordinate;
#[cfg(feature = "umi-molecule-experiment")]
pub(super) mod molcount;
mod sketch;
mod solid;
mod walk;
use sketch::Sketch;

fn visit(read: &[u8], mut emit: impl FnMut(u64)) {
    walk::visit_positioned(read, |k, _, _| emit(k));
}

pub(crate) fn count_sampled_seed_kmers(read: &[u8], counts: &mut HashMap<u64, u32>) {
    visit(read, |k| *counts.entry(k).or_insert(0) += 1);
}

fn sampled(seqs: &[Vec<u8>]) -> impl Iterator<Item = &[u8]> {
    seqs.chunks_exact(4)
        .take(50000)
        .flat_map(|p| [p[0].as_slice(), p[2].as_slice()])
}

pub(super) fn collect(seqs: &[Vec<u8>], audit: bool) -> HashMap<u64, u32> {
    if !audit {
        return solid::count(seqs);
    }
    let mut counts = HashMap::new();
    for read in sampled(seqs) {
        count_sampled_seed_kmers(read, &mut counts);
    }
    counts
}

#[cfg(test)]
mod tests;
