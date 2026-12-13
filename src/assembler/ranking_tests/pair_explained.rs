use super::ranking::select_supported_contigs_with_kmers;
use super::{path, rc};
use std::collections::HashMap;

fn reads(read: &[u8]) -> Vec<Vec<u8>> {
    vec![read.to_vec(), rc(read), read.to_vec(), rc(read)]
}

fn run(
    seqs: Vec<Vec<u8>>,
    counts: Vec<usize>,
    protected: usize,
    reads: Option<&[Vec<u8>]>,
) -> Vec<Vec<u8>> {
    let n = seqs.len();
    select_supported_contigs_with_kmers(seqs, counts, n, protected, &HashMap::new(), reads).0
}

fn mosaic() -> (Vec<u8>, Vec<u8>, Vec<u8>, Vec<Vec<u8>>) {
    let (a, b) = (path(1, 400), path(2, 400));
    let mut m = a[..200].to_vec();
    m.extend_from_slice(&b[200..]);
    let reads = [reads(&a[50..150]), reads(&b[250..350])].concat();
    (m, a, b, reads)
}

#[test]
fn read_explained_mosaic_is_removed() {
    let (m, a, b, r) = mosaic();
    let out = run(
        vec![m, a.clone(), b.clone()],
        vec![50, 100, 100],
        0,
        Some(&r),
    );
    assert_eq!(out.len(), 2);
    assert!(out.contains(&a) && out.contains(&b));
}

#[test]
fn equal_support_is_kept() {
    let (m, a, b, r) = mosaic();
    assert_eq!(
        run(vec![m, a, b], vec![100, 100, 100], 0, Some(&r)).len(),
        3
    );
}

#[test]
fn seed_is_never_removed() {
    let (m, a, b, r) = mosaic();
    let out = run(vec![m.clone(), a, b], vec![50, 100, 100], 1, Some(&r));
    assert_eq!((out.len(), out.contains(&m)), (3, true));
}
