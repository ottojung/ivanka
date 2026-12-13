use super::{haplotype, polish, reads};

#[cfg(feature = "terminal-polish-secondary-experiment")]
#[test]
fn extends_truncated_alternate_entry() {
    let h0 = haplotype(1200);
    let mut h1 = haplotype(1200);
    for i in (0..h1.len()).step_by(7) {
        h1[i] = if h1[i] == b'A' { b'C' } else { b'A' };
    }
    let reads = reads(&h1, &[], 10);
    let mut entries = vec![
        (">a".to_string(), h0[..1100].to_vec()),
        (">b".to_string(), h1[..1000].to_vec()),
    ];
    polish(&mut entries, &reads);
    assert!(
        entries[1].1.len() > 1050,
        "the alternate terminal tract is recovered"
    );
    assert!(
        h1.starts_with(&entries[1].1),
        "extension stays on the alternate haplotype"
    );
}

#[cfg(feature = "terminal-polish-secondary-experiment")]
#[test]
fn does_not_extend_an_alternate_into_a_near_copy() {
    let h = haplotype(1200);
    let reads = reads(&h, &[], 10);
    let mut entries = vec![
        (">a".to_string(), h.clone()),
        (">b".to_string(), h[..1000].to_vec()),
    ];
    polish(&mut entries, &reads);
    assert_eq!(
        entries[1].1,
        h[..1000],
        "containment guard keeps the near-copy distinct"
    );
}
