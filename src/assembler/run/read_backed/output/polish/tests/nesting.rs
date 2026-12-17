use super::{haplotype, polish, rc, reads};

/// A second haplotype: the first with a substitution every 50 bases.
pub(super) fn variant(h: &[u8]) -> Vec<u8> {
    let mut v = h.to_vec();
    for i in (25..v.len()).step_by(50) {
        v[i] = if v[i] == b'A' { b'C' } else { b'A' };
    }
    v
}

fn inside(alternate: &[u8], primary_len: usize, v: &[u8]) -> bool {
    (20..=primary_len - 20 - alternate.len()).any(|s| v[s..].starts_with(alternate))
}

#[test]
fn staggered_alternate_is_nested_inside_the_dominant_contig() {
    let h = haplotype(1200);
    let v = variant(&h);
    let reads = reads(&h, &[], 10);
    let mut entries = vec![
        (">a".to_string(), h[5..1150].to_vec()),
        (">b".to_string(), v[..1140].to_vec()),
    ];
    polish(&mut entries, &reads);
    let primary = &entries[0].1;
    assert!(
        h.starts_with(primary) && primary.len() > 1150,
        "dominant completed"
    );
    assert!(inside(&entries[1].1, primary.len(), &v), "overhang removed");
    assert!(
        entries[1].1.len() >= 1100,
        "only terminal bases are given back"
    );
}

#[test]
fn reverse_alternate_is_nested_in_its_own_orientation() {
    let h = haplotype(1200);
    let v = variant(&h);
    let reads = reads(&h, &[], 10);
    let mut entries = vec![
        (">a".to_string(), h[..1150].to_vec()),
        (">b".to_string(), rc(&v[..1140])),
    ];
    polish(&mut entries, &reads);
    assert!(inside(&rc(&entries[1].1), entries[0].1.len(), &v));
}
