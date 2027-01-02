use super::collect;
#[test]
fn only_a_whole_sample_without_solid_kmers_lowers_the_floor() {
    let read = b"ACGTTGCAAGGCTTACCGATGACCTAGGATCCATGCAAGTCG".to_vec();
    let seqs: Vec<Vec<u8>> = (0..6)
        .flat_map(|_| [read.clone(), vec![], read.clone(), vec![]])
        .collect();
    let thin = collect(&seqs, false, true);
    assert_eq!(thin.floor, 5);
    assert!(!thin.counts.is_empty() && thin.counts.values().all(|&n| n >= 5));
    let residual = collect(&seqs, false, false);
    assert_eq!((residual.counts.len(), residual.floor), (0, 15));
}
#[test]
fn a_sample_with_a_solid_kmer_keeps_the_solid_floor() {
    let read = b"ACGTTGCAAGGCTTACCGATGACCTAGGATCCATGCAAGTCG".to_vec();
    let mut seqs: Vec<Vec<u8>> = (0..6)
        .flat_map(|_| [read.clone(), vec![], read.clone(), vec![]])
        .collect();
    seqs.extend((0..10).flat_map(|_| [vec![b'A'; 40], vec![], vec![b'A'; 40], vec![]]));
    for audit in [false, true] {
        let (whole, part) = (collect(&seqs, audit, true), collect(&seqs, audit, false));
        assert_eq!((whole.floor, whole.counts), (part.floor, part.counts));
        assert_eq!(whole.floor, 15);
    }
    assert_eq!(collect(&seqs[..24], true, true).floor, 5);
}
#[test]
fn a_sample_below_the_thin_floor_takes_the_last_floor() {
    let read = b"ACGTTGCAAGGCTTACCGATGACCTAGGATCCATGCAAGTCG".to_vec();
    let seqs: Vec<Vec<u8>> = (0..2)
        .flat_map(|_| [read.clone(), vec![], read.clone(), vec![]])
        .collect();
    for audit in [false, true] {
        let thinnest = collect(&seqs, audit, true);
        assert_eq!(thinnest.floor, 3);
        assert!(thinnest.counts.values().any(|&n| n >= 3));
    }
    assert_eq!(collect(&seqs, false, false).floor, 15);
}
