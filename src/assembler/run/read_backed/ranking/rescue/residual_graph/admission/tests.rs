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

#[test]
fn shares_count_only_placed_pairs() {
    // Read errors leave most pairs unplaced; the placed ones still decide.
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 990]];
    let mut masks = vec![1; 60];
    masks.extend(vec![2; 8]);
    masks.extend(vec![0; 300]);
    assert_eq!(choose(&seqs, &[true; 2], &masks), Some((1, vec![0])));
    masks[60..68].fill(0);
    assert_eq!(choose(&seqs, &[true; 2], &masks), None);
}

#[test]
fn wide_screen_admits_a_divergent_source_only_when_enabled() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 990], vec![b'G'; 1000]];
    // 40 pairs on the primary, 10 on the divergent source, 30 on an
    // ineligible third path: the source explains 50/80 placed pairs.
    let mut masks = vec![1; 40];
    masks.extend(vec![2; 10]);
    masks.extend(vec![4; 30]);
    let expected =
        cfg!(feature = "residual-wide-source-admission-experiment").then_some((1, vec![0]));
    assert_eq!(choose(&seqs, &[true, true, false], &masks), expected);
}

#[test]
fn wide_screen_keeps_its_lower_bounds() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 990], vec![b'G'; 1000]];
    let mut low_union = vec![1; 20];
    low_union.extend(vec![2; 10]);
    low_union.extend(vec![4; 40]);
    assert_eq!(choose(&seqs, &[true, true, false], &low_union), None);
    let mut low_novel = vec![1; 40];
    low_novel.extend(vec![2; 2]);
    low_novel.extend(vec![4; 30]);
    assert_eq!(choose(&seqs, &[true, true, false], &low_novel), None);
}
