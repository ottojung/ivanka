use super::{HashMap, K};
#[cfg(feature = "umi-molecule-experiment")]
pub(super) mod molcount;
#[cfg(feature = "fragment-signature-experiment")]
pub(super) mod signature;
mod sketch;
mod solid;
#[cfg(any(
    feature = "umi-multimolecule-strand-experiment",
    feature = "fragment-signature-experiment"
))]
pub(super) mod strand;
mod walk;
use sketch::Sketch;
use walk::visit;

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
    sampled(seqs).for_each(|read| count_sampled_seed_kmers(read, &mut counts));
    counts
}

#[cfg(test)]
mod tests;
