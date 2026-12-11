use super::consolidate::{arm, pair, run};

#[test]
fn union_branch_never_withholds_a_seed() {
    let x = super::path(0x5eed, 200);
    let (seqs, counts) = arm();
    let ordered = vec![seqs[2].clone(), seqs[0].clone(), seqs[1].clone()];
    let support = vec![counts[2], counts[0], counts[1]];
    let reads = pair(&x[50..150]);
    assert_eq!(run(ordered, support, 1, Some(&reads)).len(), 1);
}

#[test]
fn union_branch_fails_open_without_reads() {
    let (seqs, counts) = arm();
    assert_eq!(run(seqs, counts, 0, None).len(), 3);
}
