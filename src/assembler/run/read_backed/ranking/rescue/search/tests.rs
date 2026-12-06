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
