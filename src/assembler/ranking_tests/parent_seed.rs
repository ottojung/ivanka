use super::*;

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

#[test]
fn seed_is_never_suppressed_and_its_child_needs_unique_content() {
    let seed = path(42, 600);
    let s = sampled(&seed);
    assert_eq!(
        run(vec![seed.clone(), path(43, 600)], vec![0, 100], 1, &s),
        2
    );
    let mut child = seed[..540].to_vec();
    child.extend(path(45, 60));
    let want = 2 - usize::from(cfg!(feature = "parent-share-experiment"));
    assert_eq!(
        run(vec![seed.clone(), child.clone()], vec![100, 5], 1, &s),
        want
    );
    let union = seed
        .windows(K)
        .filter_map(ranking::canonical_kmer)
        .collect::<std::collections::HashSet<_>>();
    let unique = child
        .windows(K)
        .filter_map(ranking::canonical_kmer)
        .find(|k| !union.contains(k))
        .unwrap();
    let mut s_unique = s;
    s_unique.insert(unique, 1);
    assert_eq!(run(vec![seed, child], vec![100, 5], 1, &s_unique), 2);
}
