use super::{haplotype, polish, reads};

#[test]
fn extension_stops_at_the_512_base_cap() {
    let h = haplotype(2000);
    let reads = reads(&h, &[], 12);
    let mut entries = vec![(">a".to_string(), h[..1000].to_vec())];
    polish(&mut entries, &reads);
    assert_eq!(
        entries[0].1.len(),
        1000 + 512,
        "right extension stops at MAX_POLISH"
    );
    assert!(h.starts_with(&entries[0].1));
}

#[test]
fn polishes_every_entry_at_least_min_length() {
    let h = haplotype(2000);
    let reads = reads(&h, &[], 12);
    let mut entries = vec![
        (">a".to_string(), h[..1000].to_vec()),
        (">b".to_string(), h[1000..].to_vec()),
    ];
    polish(&mut entries, &reads);
    assert!(entries[0].1.len() > 1000, "first entry extended");
    assert!(entries[1].1.len() > 1000, "second entry extended");
}
