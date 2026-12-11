use super::{mutate, path, prefer};

#[test]
fn dissimilar_zero_exclusive_component_is_kept() {
    let contigs = vec![path(1, 3000), path(2, 2000), path(3, 2000)];
    let mut masks = vec![0b0110; 120];
    masks.extend(vec![0b1010; 300]);
    masks.extend(vec![0b0100; 90]);
    let mut selected = vec![1];
    prefer(&mut selected, &contigs, &masks, &[true; 3], 0);
    assert_eq!(selected, vec![1]);
}

#[test]
fn alternative_without_exclusive_support_is_not_used() {
    let chosen = path(2, 2000);
    let alternative = mutate(chosen.clone(), &[500]);
    let contigs = vec![path(1, 3000), chosen, alternative];
    let mut masks = vec![0b0110; 120];
    masks.extend(vec![0b1010; 300]);
    let mut selected = vec![1];
    prefer(&mut selected, &contigs, &masks, &[true; 3], 0);
    assert_eq!(selected, vec![1]);
}
