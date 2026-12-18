use super::{haplotype, polish, reads};

#[test]
fn stops_before_competing_terminal_allele() {
    let h0 = haplotype(1200);
    let mut h1 = h0.clone();
    h1[1120] = if h0[1120] == b'A' { b'C' } else { b'A' };
    let reads = reads(&h0, &h1, 10);
    let mut entries = vec![(">a".to_string(), h0[..1100].to_vec())];
    polish(&mut entries, &reads);
    assert_eq!(entries[0].1, h0[..1120], "extension stops at the tie");
    assert_ne!(entries[0].1.get(1120), Some(&h1[1120]));
}

#[test]
fn identical_terminal_entries_are_kept_distinct() {
    let h = haplotype(1200);
    let reads = reads(&h, &[], 10);
    let contig = h[..1100].to_vec();
    let mut entries = vec![
        (">a".to_string(), contig.clone()),
        (">b".to_string(), contig.clone()),
    ];
    polish(&mut entries, &reads);
    assert_eq!(entries.len(), 2, "no clonal entry is fabricated or dropped");
    assert_eq!(
        entries[1].1,
        contig[20..],
        "the alternate is kept, nested inside the polished one"
    );
    assert!(entries[0].1.starts_with(&contig));
    assert!(h.starts_with(&entries[0].1));
}

#[test]
fn leaves_uncovered_terminal_sequence_unchanged() {
    let h = haplotype(1200);
    let reads = reads(&h, &[], 10);
    let mut contig = h[..1100].to_vec();
    for i in (0..contig.len()).step_by(10) {
        contig[i] = if contig[i] == b'A' { b'C' } else { b'A' };
    }
    let mut entries = vec![(">a".to_string(), contig.clone())];
    polish(&mut entries, &reads);
    assert_eq!(entries[0].1, contig);
}
