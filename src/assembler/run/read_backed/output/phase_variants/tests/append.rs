use super::{haplotype, helpers::entries, helpers::mutate, helpers::seq};

#[test]
fn a_near_copy_is_kept_without_a_second_cluster() {
    let a = seq(8, 2000);
    let variant = mutate(&a, 200);
    let mut contigs = entries(&[a]);
    haplotype::append(&mut contigs, vec![variant], 16);
    assert_eq!(contigs.len(), 2);
}

#[test]
fn a_near_copy_is_suppressed_between_two_clusters() {
    let a = seq(9, 2000);
    let b = seq(10, 2000);
    let variant = mutate(&a, 200);
    let mut contigs = entries(&[a, b]);
    haplotype::append(&mut contigs, vec![variant], 16);
    assert_eq!(contigs.len(), 2);
}
