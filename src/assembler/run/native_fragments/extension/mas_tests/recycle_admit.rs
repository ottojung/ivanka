use super::{pair, reads, truth};
use std::collections::HashSet;

/// Recycle admits three distinct loci under MAS.
#[test]
fn recycle_admits_three_loci_under_mas() {
    let truth = truth(12345, 270);
    let candidate = truth[..270].to_vec();
    let mut seqs = Vec::new();
    for start in [100, 110, 120] {
        seqs.extend(pair(&truth[..150], &truth[start..270]));
    }
    let data = reads(seqs);
    let candidates = vec![(candidate.clone(), 15)];
    let contigs = vec![truth[..150].to_vec(), truth[..100].to_vec()];
    assert!(!super::super::evidence::eligible_mas(&contigs, &candidates, &data).is_empty());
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
    assert_eq!(contigs, vec![candidate]);
}
