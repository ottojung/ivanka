use super::choose;

#[test]
fn choose_pair_with_independently_witnessed_gain() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 1000], vec![b'T'; 1000]];
    let mut masks = vec![3; 60];
    masks.extend(vec![4; 30]);
    masks.extend(vec![0; 10]);
    assert_eq!(choose(&seqs, &[true; 3], &masks), Some((0, 2)));
}

#[test]
fn reject_weak_second_path() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 1000]];
    let mut masks = vec![1; 95];
    masks.extend(vec![2; 5]);
    assert_eq!(choose(&seqs, &[true; 2], &masks), None);
}

#[test]
fn weak_replacement_cannot_discard_established_path() {
    // The pair covers 63/69 placeable pairs, but only 21% more than
    // the established path. Neither component is that path.
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 1000], vec![b'T'; 1000]];
    let mut masks = vec![3; 26];
    masks.extend(vec![5; 26]);
    masks.extend(vec![2; 5]);
    masks.extend(vec![4; 6]);
    masks.extend(vec![0; 37]);
    assert_eq!(choose(&seqs, &[true; 3], &masks), None);
}

#[test]
fn strong_replacement_can_discard_established_path() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 1000], vec![b'T'; 1000]];
    let mut masks = vec![3; 20];
    masks.extend(vec![5; 20]);
    masks.extend(vec![2; 15]);
    masks.extend(vec![4; 15]);
    masks.extend(vec![0; 30]);
    assert_eq!(choose(&seqs, &[true; 3], &masks), Some((1, 2)));
}

#[test]
fn replacement_that_discards_established_pairs() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 1000], vec![b'T'; 1000]];
    let hist = [(1u16, 1), (2, 5), (3, 11), (4, 11), (6, 10), (7, 12)];
    let masks: Vec<u16> = hist.iter().flat_map(|&(m, n)| vec![m; n]).collect();
    let expected = if cfg!(feature = "haplotype-owner-experiment")
        && !cfg!(feature = "haplotype-owner-exchange")
    {
        (0, 2)
    } else {
        (1, 2)
    };
    assert_eq!(choose(&seqs, &[true; 3], &masks), Some(expected));
}
