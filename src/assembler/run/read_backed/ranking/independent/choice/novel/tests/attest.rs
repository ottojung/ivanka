use super::{collect, sequence};

#[test]
fn weak_component_support_does_not_attest_a_near_copy() {
    let primary = sequence(600, 41);
    let near = primary.clone();
    let contigs = vec![primary.clone(), near];
    // 40 exclusive pairs is below the absolute floor even though it is a
    // large share of the placed pairs: a tiny component is not a haplotype.
    let masks: Vec<u16> = [vec![1u16; 60], vec![0b10; 40], vec![0; 100]].concat();
    let emitted = vec![(">primary".to_string(), primary)];
    assert!(collect(&emitted, &contigs, &[true, true], 0, &masks).is_empty());
}
