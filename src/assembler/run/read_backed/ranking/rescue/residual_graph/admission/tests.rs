use super::{choose, rank};

#[test]
fn requires_residual_support_and_comparable_lengths() {
    let seqs = vec![vec![b'A'; 1000], vec![b'C'; 990], vec![b'G'; 1000]];
    let mut masks = vec![5; 60];
    masks.extend(vec![2; 8]);
    masks.extend(vec![0; 32]);
    assert_eq!(
        choose(&seqs, &[true; 3], &masks),
        Some((vec![1], vec![0, 2]))
    );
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
    assert_eq!(choose(&seqs, &[true; 2], &masks), Some((vec![1], vec![0])));
    masks[60..68].fill(0);
    assert_eq!(choose(&seqs, &[true; 2], &masks), None);
}

#[test]
fn ranks_seed_sources_by_novel_then_union_then_index() {
    let seqs = vec![
        vec![b'A'; 1000],
        vec![b'C'; 990],
        vec![b'G'; 1000],
        vec![b'T'; 500],
    ];
    // placed = 338; alt 3 is not length-comparable with the primary.
    let hist = [
        (1, 5),
        (3, 100),
        (5, 90),
        (9, 80),
        (2, 25),
        (4, 20),
        (8, 18),
    ];
    assert_eq!(rank::ranked(&seqs, &[true; 4], &hist, 338), vec![1, 2]);
    assert_eq!(
        rank::ranked(&seqs, &[true, true, false, true], &hist, 338),
        vec![1]
    );
}
