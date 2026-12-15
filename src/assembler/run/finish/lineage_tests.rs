use super::lineage::{compose, extend, remap};

#[test]
fn remap_follows_retained_sequences() {
    let originals = vec![b"a".to_vec(), b"b".to_vec(), b"c".to_vec()];
    let kept = vec![b"c".to_vec(), b"a".to_vec()];
    assert_eq!(remap(&originals, &kept, &[7, 8, 9]), vec![9, 7]);
}

#[test]
fn appended_contigs_get_fresh_groups() {
    let mut parents = vec![0, 0, 3];
    extend(&mut parents, 2);
    assert_eq!(parents, vec![0, 0, 3, 4, 5]);
}

#[test]
fn remap_gives_new_sequences_fresh_groups() {
    let originals = vec![b"a".to_vec(), b"b".to_vec()];
    let kept = vec![b"new".to_vec(), b"a".to_vec(), b"newer".to_vec()];
    assert_eq!(remap(&originals, &kept, &[2, 3]), vec![4, 2, 5]);
}

#[test]
fn replacement_after_selection_gets_fresh_group() {
    // Selected at the cap: contigs 0 and 1 are pieces of group 0. A rescue
    // replacing contig 1 in place must not inherit that group.
    let selected = vec![b"left".to_vec(), b"victim".to_vec(), b"other".to_vec()];
    let mut kept = selected.clone();
    kept[1] = b"rescue".to_vec();
    assert_eq!(remap(&selected, &kept, &[0, 0, 1]), vec![0, 2, 1]);
}

#[test]
fn later_split_forms_a_new_group_only_for_its_pieces() {
    // Contig 0 is one piece of group 0; contig 1 is group 5; contig 2 is
    // another piece of group 0.
    let base = vec![0, 5, 0];
    // A later split turns contig 1 into two pieces; nothing else splits.
    let split = vec![0, 1, 1, 2];
    assert_eq!(compose(&base, &split), vec![0, 6, 6, 0]);
}
