use super::*;

fn run(
    seqs: Vec<Vec<u8>>,
    support: Vec<usize>,
    sampled: &std::collections::HashMap<u64, u32>,
) -> usize {
    select_supported_contigs_with_kmers(seqs, support, 16, 0, sampled, None)
        .0
        .len()
}

#[test]
fn disjoint_and_unsampled_candidates_are_kept() {
    let parent = path(15, 600);
    let disjoint = path(16, 600);
    let sampled = sampled(&parent);
    assert_eq!(run(vec![parent, disjoint], vec![100, 5], &sampled), 2);
    let empty = std::collections::HashMap::new();
    let parent = path(17, 600);
    let mut child = parent[..540].to_vec();
    child.extend(path(18, 60));
    assert_eq!(run(vec![parent, child], vec![100, 5], &empty), 2);
}

#[test]
fn two_snv_haplotype_needs_sampled_unique_content() {
    let parent = path(18, 600);
    let mut child = parent.clone();
    child[200] = if child[200] == b'A' { b'C' } else { b'A' };
    child[400] = if child[400] == b'A' { b'C' } else { b'A' };
    let mut sampled = sampled(&parent);
    let want = if cfg!(feature = "parent-share-experiment") {
        1
    } else {
        2
    };
    assert_eq!(
        run(vec![parent.clone(), child.clone()], vec![100, 10], &sampled),
        want
    );
    let union = parent
        .windows(K)
        .filter_map(ranking::canonical_kmer)
        .collect::<std::collections::HashSet<_>>();
    let unique = child
        .windows(K)
        .filter_map(ranking::canonical_kmer)
        .find(|k| !union.contains(k))
        .unwrap();
    sampled.insert(unique, 1);
    assert_eq!(run(vec![parent, child], vec![100, 10], &sampled), 2);
}
