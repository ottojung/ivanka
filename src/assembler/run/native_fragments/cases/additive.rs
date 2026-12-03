use super::{reads, repeated_fragment, sequence};

#[test]
fn additive_fill_uses_only_free_slots() {
    let a = sequence(60, 2);
    let b = sequence(60, 3);
    let mut covered = sequence(120, 1);
    covered.extend_from_slice(&a[..50]);
    let mut contigs = vec![covered.clone()];
    let mut data = reads();
    data.seqs = repeated_fragment(&a, 30);
    data.seqs.extend(repeated_fragment(&b, 16));
    assert_eq!(
        super::super::retain(&mut contigs, &data, 16, None, 1).unwrap(),
        2
    );
    assert_eq!(contigs[0], covered);
    assert_eq!(contigs[1], b);
    assert_eq!(contigs[2], a);
}

#[test]
fn additive_fill_respects_cap() {
    let a = sequence(60, 4);
    let b = sequence(60, 5);
    let mut data = reads();
    data.seqs = repeated_fragment(&a, 20);
    data.seqs.extend(repeated_fragment(&b, 20));
    let mut contigs = vec![sequence(120, 1)];
    assert_eq!(
        super::super::retain(&mut contigs, &data, 2, None, 1).unwrap(),
        1
    );
    assert_eq!(contigs.len(), 2);
}

#[test]
fn repeated_novel_keys_do_not_outvote_distinct_evidence() {
    use std::collections::HashSet;
    let repeated = vec![b'A'; 120];
    let diverse = sequence(60, 19);
    let mut represented = HashSet::new();
    let mut contigs = Vec::new();
    assert_eq!(super::represent::novel_count(&represented, &repeated), 1);
    assert_eq!(
        super::super::additive::fill(
            &mut contigs,
            &mut represented,
            &[(repeated, 30), (diverse.clone(), 20)],
            1,
        ),
        1
    );
    assert_eq!(contigs, vec![diverse]);
}
