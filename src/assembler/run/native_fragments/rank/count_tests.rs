//! Pair votes for each read identity (output lock, audit B).
use super::{counts, reads, sequence, Reads};

fn library(pairs: &[(&[u8], &[u8])]) -> Reads {
    let rc = |s: &[u8]| -> Vec<u8> {
        let flip = |c: &u8| b"TGCA"[b"ACGT".iter().position(|d| d == c).unwrap()];
        s.iter().rev().map(flip).collect()
    };
    let mut data = reads();
    for (x, y) in pairs {
        data.seqs.extend([x.to_vec(), rc(x), y.to_vec(), rc(y)]);
    }
    data
}

fn votes(data: &Reads, s: &[u8]) -> Option<usize> {
    counts(data)
        .0
        .values()
        .find(|(o, _)| *o == s)
        .map(|&(_, n)| n)
}

#[test]
fn each_distinct_mate_of_a_pair_votes_once() {
    let (a, b) = (sequence(60, 11), sequence(60, 12));
    // The same pair twice counts once, and each mate votes.
    let data = library(&[(&a, &b), (&a, &b)]);
    assert_eq!(counts(&data).1, 1);
    assert_eq!((votes(&data, &a), votes(&data, &b)), (Some(1), Some(1)));
    // A pair of two equal mates votes once.
    assert_eq!(votes(&library(&[(&b, &b)]), &b), Some(1));
}
