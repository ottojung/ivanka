use super::output::retain_siblings;
use super::{index, island, ranking, scoring, tiling, trimming, Reads};
mod ranking_cases;
mod support_scope;
mod tiling_cases;
mod trimming_cases;

fn entries(seqs: &[&[u8]]) -> Vec<(String, Vec<u8>)> {
    seqs.iter()
        .map(|seq| {
            (
                format!(">ivanka_{} len={}", seq.len(), seq.len()),
                seq.to_vec(),
            )
        })
        .collect()
}

#[test]
fn complementary_sibling_is_retained_exactly_once() {
    let contigs = vec![b"left".to_vec(), b"right".to_vec(), b"other".to_vec()];
    let lineage = vec![0, 0, 1];
    let mut selected = entries(&[&b"right"[..]]);
    retain_siblings(&mut selected, &contigs, &lineage, 1, 4);
    assert_eq!(selected.len(), 2);
    assert_eq!(selected[1].1, contigs[0]);
    // A second pass must not duplicate an already selected sequence.
    retain_siblings(&mut selected, &contigs, &lineage, 1, 4);
    assert_eq!(selected.len(), 2);
}

#[test]
fn unrelated_and_capped_pieces_are_not_added() {
    let contigs = vec![b"left".to_vec(), b"right".to_vec(), b"other".to_vec()];
    let lineage = vec![0, 0, 1];
    let mut selected = entries(&[&b"right"[..]]);
    retain_siblings(&mut selected, &contigs, &lineage, 2, 4);
    assert_eq!(selected.len(), 1, "different lineage is untouched");
    retain_siblings(&mut selected, &contigs, &lineage, 1, 1);
    assert_eq!(selected.len(), 1, "max is a hard bound");
}
