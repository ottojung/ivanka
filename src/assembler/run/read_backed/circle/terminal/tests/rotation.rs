use super::fixture::{library, path};
use super::{coverage, linearize};

#[test]
fn sampled_support_seam_is_the_deepest_interior_dip() {
    let mut depth = vec![20u32; 3000];
    for slot in &mut depth[1450..1550] {
        *slot = 0;
    }
    let cut = coverage::seam_depth(&depth).unwrap();
    assert!((1450..1550).contains(&cut), "cut {cut} not in the dip");
    assert_eq!(coverage::seam_depth(&vec![20u32; 3000]), None);
    assert_eq!(coverage::seam_depth(&vec![0u32; 3000]), None);
}

#[test]
fn open_junction_is_left_alone() {
    let sequence = path(11, 1600);
    let tail = path(12, 16);
    let reads = library(&sequence, &tail, 3);
    assert!(linearize(&sequence, &reads).is_none());
}
