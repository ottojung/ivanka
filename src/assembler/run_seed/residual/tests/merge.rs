use super::helpers::haplotype;
use super::novel;

#[test]
fn merge_keeps_only_novel_sequence() {
    let first = haplotype(1, 1000);
    let mut contigs = vec![first.clone()];
    let mut support = vec![10];
    let duplicate = novel(&mut contigs, &mut support, vec![first.clone()], vec![9]);
    assert_eq!(duplicate, 0);
    let mut extended = first;
    extended.extend(haplotype(3, 300));
    let extension = novel(&mut contigs, &mut support, vec![extended], vec![8]);
    assert_eq!(extension, 1);
    let distinct = novel(&mut contigs, &mut support, vec![haplotype(2, 900)], vec![7]);
    assert_eq!(distinct, 1);
    assert_eq!(contigs.len(), 3);
    assert_eq!(support, vec![10, 8, 7]);
}
