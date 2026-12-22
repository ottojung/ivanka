use super::*;

fn near_child(seed: u64, shared: usize) -> (Vec<u8>, Vec<u8>) {
    let parent = path(seed, 600);
    let mut child = parent[..shared].to_vec();
    child.extend(path(seed ^ 1, 600 - shared));
    (parent, child)
}

fn run(
    seqs: Vec<Vec<u8>>,
    support: Vec<usize>,
    protected: usize,
    sampled: &std::collections::HashMap<u64, u32>,
) -> usize {
    select_supported_contigs_with_kmers(seqs, support, 16, protected, sampled, None)
        .0
        .len()
}

fn novel(seq: &[u8], parent: &[u8]) -> u64 {
    let union = parent
        .windows(K)
        .filter_map(ranking::canonical_kmer)
        .collect::<std::collections::HashSet<_>>();
    seq.windows(K)
        .filter_map(ranking::canonical_kmer)
        .find(|k| !union.contains(k))
        .unwrap()
}

#[test]
fn near_identical_low_share_follows_the_experiment() {
    let (parent, child) = near_child(11, 540);
    let sampled = sampled(&parent);
    // The experiment suppresses one more contig; the default keeps both.
    let want = 2 - usize::from(cfg!(feature = "parent-share-experiment"));
    assert_eq!(run(vec![parent, child], vec![100, 10], 0, &sampled), want);
}

#[test]
fn boundaries_protect_share_unique_content_and_seeds() {
    let (parent, child) = near_child(12, 540);
    let base = sampled(&parent);
    assert_eq!(run(vec![parent, child], vec![100, 15], 0, &base), 2);
    let (parent, child) = near_child(13, 540);
    let mut sampled_unique = sampled(&parent);
    sampled_unique.insert(novel(&child, &parent), 1);
    assert_eq!(
        run(vec![parent, child], vec![100, 5], 0, &sampled_unique),
        2
    );
    let (parent, child) = near_child(14, 540);
    assert_eq!(run(vec![parent, child], vec![100, 5], 2, &base), 2);
}
