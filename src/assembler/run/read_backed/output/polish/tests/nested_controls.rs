use super::nesting::variant;
use super::{haplotype, polish, reads};

#[test]
fn alternate_already_inside_is_unchanged() {
    let h = haplotype(1200);
    let v = variant(&h);
    let reads = reads(&h, &[], 10);
    let alternate = v[100..1000].to_vec();
    let mut entries = vec![
        (">a".to_string(), h[..1150].to_vec()),
        (">b".to_string(), alternate.clone()),
    ];
    polish(&mut entries, &reads);
    assert_eq!(entries[1].1, alternate);
}
