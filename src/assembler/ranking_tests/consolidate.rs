use super::*;

// A candidate that concatenates two disjoint paths is covered by their union
// but by neither one alone.
pub(super) fn arm() -> (Vec<Vec<u8>>, Vec<usize>) {
    let (x, y) = (super::path(0x5eed, 200), super::path(0xf00d, 200));
    let mut candidate = x.clone();
    candidate.extend(&y);
    let mut left = x;
    left.extend(&y[..K]);
    (vec![left, y, candidate], vec![300, 300, 100])
}

pub(super) fn pair(read: &[u8]) -> Vec<Vec<u8>> {
    let reverse = super::rc(read);
    vec![read.to_vec(), reverse.clone(), read.to_vec(), reverse]
}

pub(super) fn run(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    protected: usize,
    reads: Option<&[Vec<u8>]>,
) -> Vec<Vec<u8>> {
    select_supported_contigs_with_kmers(seqs, counts, 16, protected, &Default::default(), reads).0
}

#[test]
fn union_covered_without_junction_read_is_suppressed() {
    let x = super::path(0x5eed, 200);
    let (seqs, counts) = arm();
    let reads = pair(&x[50..150]);
    let kept = run(seqs, counts, 0, Some(&reads));
    assert_eq!(
        (kept.len(), kept.iter().any(|c| c.len() == 400)),
        (2, false)
    );
}

#[test]
fn junction_spanning_read_keeps_union_covered() {
    let (x, y) = (super::path(0x5eed, 200), super::path(0xf00d, 200));
    let (seqs, counts) = arm();
    let mut junction = x[150..].to_vec();
    junction.extend(&y[..50]);
    let reads = pair(&junction);
    assert_eq!(run(seqs, counts, 0, Some(&reads)).len(), 3);
}
