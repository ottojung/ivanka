use super::helpers::haplotype;
use super::union_novel;

#[test]
fn output_keeps_only_union_novel_contigs() {
    let first = haplotype(1, 1000);
    let duplicate = first.clone();
    let distinct = haplotype(2, 900);
    let kept = union_novel(&[first], vec![duplicate, distinct]);
    let expected = if cfg!(feature = "haplotype-owner-experiment") {
        1
    } else {
        2
    };
    assert_eq!(kept.len(), expected);
}

#[cfg(feature = "haplotype-owner-experiment")]
#[test]
fn a_near_copy_does_not_reserve_an_output_slot() {
    let first = haplotype(3, 1200);
    let near = haplotype(3, 1000);
    assert!(union_novel(&[first], vec![near]).is_empty());
}
