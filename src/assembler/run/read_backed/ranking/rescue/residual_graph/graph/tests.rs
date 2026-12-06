use super::{canonical, rc};
#[test]
fn canonical_edges_preserve_orientation_and_ambiguity() {
    let s = b"ACCGTTGACGTTACGTACGTCCGTACGTAGCATGC";
    let a: Vec<_> = canonical(s).map(|(_, w)| w).collect();
    let b: Vec<_> = canonical(&rc(s)).map(|(_, w)| w).collect();
    assert_eq!(a, b.into_iter().rev().collect::<Vec<_>>());
    assert!(canonical(&[b'N'; 64]).next().is_none());
}
