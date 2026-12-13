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

#[test]
fn exclusive_haplotype_read_is_kept() {
    let major = path(3, 400);
    let mut minor = major.clone();
    minor[200] = if minor[200] == b'A' { b'C' } else { b'A' };
    let r = reads(&minor[150..250]);
    let out = run(vec![major, minor.clone()], vec![100, 50], 0, Some(&r));
    assert_eq!((out.len(), out.contains(&minor)), (2, true));
}

#[test]
fn absent_reads_fail_open() {
    let (a, b) = (path(1, 400), path(2, 400));
    let mut m = a[..200].to_vec();
    m.extend_from_slice(&b[200..]);
    assert_eq!(run(vec![m, a, b], vec![50, 100, 100], 0, None).len(), 3);
}

#[test]
fn single_contig_is_kept() {
    let seq = path(4, 200);
    let r = reads(&seq[20..120]);
    let out = run(vec![seq.clone()], vec![10], 0, Some(&r));
    assert_eq!(out, vec![seq]);
}
