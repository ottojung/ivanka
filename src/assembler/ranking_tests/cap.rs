use super::*;

#[test]
fn cap_respects_protected_prefix_and_limit() {
    // Selection compares each candidate against every retained contig, so the
    // fixture stays just large enough to exercise truncation at the cap. The
    // production limit is 16; a 1000-contig fixture only multiplied that
    // quadratic work without covering a distinct selection rule.
    let seqs = (1..=120).map(|n| vec![b'A'; n]).collect::<Vec<_>>();
    let counts = (1..=120).collect::<Vec<_>>();
    let out = select_supported_contigs(seqs, counts, 100, 1);
    assert!(out.len() <= 100);
    assert!(out.len() > 1);
    assert_eq!(out[0].len(), 1);
    assert_eq!(out[1].len(), 120);
    assert!(!out.iter().any(|s| s.len() == 31));
}
