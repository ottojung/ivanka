use super::{encode, Hit, Reads, K};

#[test]
fn bitset_deduplicates_orientations_and_handles_odd_read_count() {
    let contig = b"ACGT".repeat(10);
    let mut read = contig.clone();
    read.push(b'T');

    let mut index = std::collections::HashMap::new();
    index.insert(
        encode(&contig[..K]).unwrap(),
        (0..3).map(|read| Hit { read, pos: 0 }).collect(),
    );
    let reads = Reads {
        seqs: vec![read.clone(), read.clone(), read],
        index: index.into_iter().collect(),
        max_read_len: 41,
        seed_counts: Default::default(),
        overhang_cache: Default::default(),
        molecules: Vec::new(),
        molecule_umis: Vec::new(),
        overlength_rejections: Default::default(),
    };
    let (overhangs, ids) = reads.overhangs_with_ids(&contig);
    assert_eq!((ids, overhangs), (vec![0, 1], vec![vec![b'T'], vec![b'T']]));
}

#[test]
fn terminal_index_dedup_preserves_repetitive_high_depth_overhangs() {
    let mut seqs = Vec::with_capacity(40_000);
    for _ in 0..20_000 {
        seqs.extend([vec![b'A'; 43], vec![b'T'; 43]]);
    }
    let index = super::build_index(&seqs);
    assert_eq!(
        index.get(&encode(&[b'A'; K]).unwrap()).unwrap().len(),
        40_000
    );
    let reads = Reads {
        seqs,
        index,
        max_read_len: 43,
        seed_counts: Default::default(),
        overhang_cache: Default::default(),
        molecules: Vec::new(),
        molecule_umis: Vec::new(),
        overlength_rejections: Default::default(),
    };
    let (overhangs, ids) = reads.overhangs_with_ids(&[b'A'; K]);
    assert_eq!(ids.len(), 20_000);
    assert!(overhangs.iter().all(|suffix| suffix == &vec![b'A'; 12]));
}
