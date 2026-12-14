use super::extend_forked;
use super::haplotypes;
use super::mixed_reads;

#[test]
fn sibling_keeps_majority_phase() {
    let (h0, h1) = haplotypes(200, &[70, 110, 150]);
    let reads = mixed_reads(&h0, &h1);
    let done = extend_forked(h0[..31].to_vec(), &reads, 4, 1);
    let (sibling, support) = done.sibling.expect("majority branch must grow");
    assert!(support > 0);
    for site in [70, 110, 150] {
        assert_eq!(
            sibling[site], h0[site],
            "sibling keeps majority phase at {site}"
        );
    }
    assert!(sibling.len() >= 180);
}
