use super::choose;

#[test]
fn ambiguous_pairs_can_explain_split_loss_but_not_exclusive_support() {
    let seqs = vec![vec![b'A'; 1800], vec![b'A'; 1000], vec![b'C'; 1000]];
    let mut masks = vec![(3, 3); 45];
    masks.extend(vec![(5, 5); 45]);
    masks.extend(vec![(1, 3); 6]); // exact but ambiguous placement in first split
    masks.extend(vec![(1, 1); 4]); // genuinely lost
    assert_eq!(choose(&seqs, &[(1, 2)], &masks), Some((1, 2)));
    for m in &mut masks[90..96] {
        m.1 = 1;
    }
    assert_eq!(choose(&seqs, &[(1, 2)], &masks), None);
    let masks = vec![(1, 7); 100];
    assert_eq!(choose(&seqs, &[(1, 2)], &masks), None);
}
