use super::{pair, reads, truth};
use std::collections::HashSet;

/// Recycle refuses the one-locus clonal candidate under MAS.
/// Default-off keeps the established record-counting recycle.
#[test]
fn recycle_refuses_one_locus_under_mas() {
    let truth = truth(12345, 270);
    let candidate = truth[..270].to_vec();
    let mut seqs = Vec::new();
    for len in 130..=144 {
        seqs.extend(pair(&truth[..len], &truth[100..270]));
    }
    let data = reads(seqs);
    let candidates = vec![(candidate.clone(), 15)];
    let contigs = vec![truth[..150].to_vec(), truth[..100].to_vec()];
    assert!(super::super::evidence::eligible(&contigs, &candidates, &data, None).len() == 1);
    assert!(super::super::evidence::eligible_mas(&contigs, &candidates, &data).is_empty());
    let mut contigs = vec![truth[..150].to_vec(), truth[..100].to_vec()];
    let mut represented = HashSet::new();
    for old in &contigs {
        super::super::represent::cover(&mut represented, old);
    }
    super::super::super::recycle::verified(
        &mut contigs,
        &mut represented,
        &candidates,
        0,
        2,
        &data,
        false,
    );
    assert_eq!(contigs, vec![candidate]);
    let mut contigs = vec![truth[..150].to_vec(), truth[..100].to_vec()];
    let mut represented = HashSet::new();
    for old in &contigs {
        super::super::represent::cover(&mut represented, old);
    }
    super::super::super::recycle::verified(
        &mut contigs,
        &mut represented,
        &candidates,
        0,
        2,
        &data,
        true,
    );
    assert_eq!(contigs, vec![truth[..150].to_vec(), truth[..100].to_vec()]);
}
