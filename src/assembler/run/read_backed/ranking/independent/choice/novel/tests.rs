use super::{collect, near_copy};

fn sequence(length: usize, seed: u64) -> Vec<u8> {
    let mut state = seed;
    (0..length)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(state >> 33) as usize & 3]
        })
        .collect()
}

#[test]
fn one_mutation_is_a_near_copy() {
    let original = sequence(2000, 7);
    let mut edited = original.clone();
    edited[1000] = if edited[1000] == b'A' { b'C' } else { b'A' };
    assert!(near_copy(&edited, &original));
    assert!(near_copy(&original, &edited));
}

#[test]
fn reverse_complement_is_a_near_copy() {
    let original = sequence(400, 11);
    let reverse = crate::assembler::run::rc(&original);
    assert!(near_copy(&reverse, &original));
}

#[test]
fn unrelated_sequence_is_novel() {
    assert!(!near_copy(&sequence(400, 13), &sequence(400, 17)));
}

#[test]
fn collects_only_novel_supported_paths() {
    let primary = sequence(600, 19);
    let near = primary.clone();
    let novel = sequence(600, 23);
    let contigs = vec![primary.clone(), near, novel.clone()];
    let mut masks = vec![1u16];
    masks.extend(std::iter::repeat_n(0b11, 50));
    masks.extend(std::iter::repeat_n(0b10, 120));
    masks.extend(std::iter::repeat_n(0b100, 120));
    let emitted = vec![(">primary".to_string(), primary)];
    let kept = collect(&emitted, &contigs, &[true, true, true], 0, &masks);
    assert_eq!(kept, vec![novel]);
}

#[test]
fn sparse_pair_placement_collects_nothing() {
    let contigs = vec![sequence(600, 29), sequence(600, 31)];
    let masks: Vec<u16> = [vec![0b10; 120], vec![0; 481]].concat();
    assert!(collect(&[], &contigs, &[true, true], 0, &masks).is_empty());
}
