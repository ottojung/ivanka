use super::{collect, sequence};

#[test]
fn collects_only_novel_supported_paths() {
    let primary = sequence(600, 19);
    let near = primary.clone();
    let novel = sequence(600, 23);
    let contigs = vec![primary.clone(), near.clone(), novel.clone()];
    let mut masks = vec![1u16];
    masks.extend(std::iter::repeat_n(0b11, 50));
    masks.extend(std::iter::repeat_n(0b10, 120));
    masks.extend(std::iter::repeat_n(0b100, 120));
    let emitted = vec![(">primary".to_string(), primary)];
    let kept = collect(&emitted, &contigs, &[true, true, true], 0, &masks);
    // The unrelated path is always collected. The near-copy is dropped
    // unless the component experiment is enabled and its own pairs attest it.
    assert!(kept.iter().any(|(seq, _)| seq == &novel));
    #[cfg(not(feature = "component-near-copy-experiment"))]
    assert_eq!(kept.len(), 1);
    #[cfg(feature = "component-near-copy-experiment")]
    assert!(kept.iter().any(|(seq, own)| seq == &near && *own));
}
