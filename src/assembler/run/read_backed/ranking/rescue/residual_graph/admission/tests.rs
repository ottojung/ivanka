use super::choose;

#[test]
fn requires_residual_support_and_comparable_lengths() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 990], vec![b'G'; 1000]];
    let mut masks = vec![5; 60];
    masks.extend(vec![2; 8]);
    masks.extend(vec![0; 32]);
    assert_eq!(choose(&seqs, &[true; 3], &masks), Some((1, vec![0, 2])));
    masks[60..68].fill(3);
    assert_eq!(choose(&seqs, &[true; 3], &masks), None);
    assert_eq!(choose(&seqs, &[true, false, true], &masks), None);
}
