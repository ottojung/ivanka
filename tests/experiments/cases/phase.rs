use super::{extend_contig, mas3, truth};

/// C3a (phase-negative, shuffle): mates shuffled against unrelated reads
/// carry no phase-coherent extension; MAS3 never adds the full extension.
#[test]
fn shuffled_mates_never_add_the_full_extension() {
    let a = truth(12345, 270);
    let other = truth(777, 270);
    let pairs = vec![
        (a[..150].to_vec(), other[..150].to_vec()),
        (a[5..150].to_vec(), other[10..160].to_vec()),
        (a[10..150].to_vec(), other[20..170].to_vec()),
    ];
    let (out, record) = extend_contig(&a[..150], &pairs, &mas3());
    assert_eq!(out, a[..150]);
    assert!(record.right_added + record.left_added < 120);
}

/// C3b (phase-negative, mix2): with two truths mixed, MAS3 extends only
/// along one truth (exact substring, never a mosaic of both).
#[test]
fn two_truth_mixture_extends_along_one_truth_only() {
    let a = truth(12345, 270);
    let mut b = a[..150].to_vec();
    b.extend_from_slice(&truth(999, 120));
    let pairs = vec![
        (a[..150].to_vec(), a[120..270].to_vec()),
        (a[5..150].to_vec(), a[122..270].to_vec()),
        (a[10..150].to_vec(), a[125..270].to_vec()),
        (b[15..150].to_vec(), b[125..270].to_vec()),
    ];
    let (out, record) = extend_contig(&a[..150], &pairs, &mas3());
    assert_eq!(out, a);
    assert!(record.support_anchors >= 3);
    assert_ne!(out, b);
}
