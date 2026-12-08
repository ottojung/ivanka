use super::helpers::{haplotype, pair, reads};
use super::{append, extend};

// Mixed support units cannot reach ranking: `extend` borrows the selection
// vectors immutably and returns only sequences, so the compiler forbids the
// residual counts from being written back into them.
#[test]
fn extend_returns_fresh_without_touching_selection_inputs() {
    let majority = haplotype(1, 800);
    let minority = haplotype(2, 800);
    let mut pairs = Vec::new();
    for i in 0..8 {
        let window = i * 50;
        pairs.push(pair(
            &majority[window..window + 150],
            &majority[window + 200..window + 350],
        ));
        pairs.push(pair(
            &minority[window..window + 150],
            &minority[window + 200..window + 350],
        ));
    }
    let all = reads(pairs);
    let contigs = vec![majority.clone()];
    let support = vec![100];
    let fresh = extend(&all, &contigs, &support, 3).unwrap();
    assert_eq!(contigs, vec![majority]);
    assert_eq!(support, vec![100]);
    assert!(fresh.iter().all(|contig| !contig.is_empty()));
}

#[test]
fn append_keeps_the_selection_vector_intact() {
    let original = haplotype(1, 800);
    let mut contigs = vec![original.clone()];
    append(&mut contigs, vec![haplotype(2, 900)], 16, 0);
    assert_eq!(contigs[0], original);
    assert_eq!(contigs.len(), 2);
}
