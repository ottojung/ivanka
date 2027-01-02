use super::{haplotype, helpers::entries, helpers::mutate, helpers::seq, near_copy};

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

#[test]
fn several_clusters_delegate_to_the_ordinary_policy() {
    let a = seq(11, 2000);
    let b = seq(12, 2000);
    let variants = vec![mutate(&a, 200), mutate(&b, 200), seq(13, 1500)];
    let mut feature = entries(&[a, b]);
    let mut ordinary = feature.clone();
    haplotype::append(&mut feature, variants.clone(), 16);
    near_copy::append(&mut ordinary, variants, 16);
    assert_eq!(feature, ordinary);
}

#[test]
fn one_cluster_emits_the_whole_family() {
    let a = seq(14, 2000);
    let variants = vec![a[..1500].to_vec(), mutate(&a, 200)];
    let mut contigs = entries(&[a]);
    haplotype::append(&mut contigs, variants, 16);
    assert_eq!(contigs.len(), 3);
}

#[test]
fn one_cluster_respects_the_cap() {
    let a = seq(15, 2000);
    let variants = vec![a[..1500].to_vec(), mutate(&a, 200), mutate(&a, 100)];
    let mut contigs = entries(&[a]);
    haplotype::append(&mut contigs, variants, 2);
    assert_eq!(contigs.len(), 2);
}
