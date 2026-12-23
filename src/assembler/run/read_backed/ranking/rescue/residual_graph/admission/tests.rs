use super::ranked;

#[test]
fn requires_residual_support_and_comparable_lengths() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 990], vec![b'G'; 1000]];
    let mut masks = vec![5; 60];
    masks.extend(vec![2; 8]);
    masks.extend(vec![0; 32]);
    assert_eq!(
        ranked(&seqs, &[true; 3], &masks),
        Some((vec![1], vec![0, 2]))
    );
    masks[60..68].fill(3);
    assert_eq!(ranked(&seqs, &[true; 3], &masks), None);
    assert_eq!(ranked(&seqs, &[true, false, true], &masks), None);
}

#[test]
fn shares_count_only_placed_pairs() {
    // Read errors leave most pairs unplaced; the placed ones still decide.
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 990]];
    let mut masks = vec![1; 60];
    masks.extend(vec![2; 8]);
    masks.extend(vec![0; 300]);
    assert_eq!(ranked(&seqs, &[true; 2], &masks), Some((vec![1], vec![0])));
    masks[60..68].fill(0);
    assert_eq!(ranked(&seqs, &[true; 2], &masks), None);
}
