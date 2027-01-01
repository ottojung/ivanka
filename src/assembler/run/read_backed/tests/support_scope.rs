use super::{index, ranking, scoring, Reads};

#[test]
fn alternative_path_count_does_not_change_local_read_support() {
    let seq = b"ACGTTGCAAGATCTGACTTAGCGGACTACATGCGTACCCGATTATGACTGGGCCATGCGTC";
    let mut reads = Reads {
        seqs: Vec::new(),
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: seq.len(),
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    };
    for _ in 0..3 {
        reads
            .seqs
            .extend([seq.to_vec(), seq.to_vec(), seq.to_vec(), seq.to_vec()]);
    }
    let one = vec![seq.to_vec()];
    let solo = scoring::count(&one, &reads, &index::build(&one));
    assert!(solo.coverage[0] > 0);
    // Three pairs, each counted once; an unrelated contig gets none.
    let other = vec![b"TTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTTT".to_vec()];
    assert_eq!(solo.pairs[0], 3);
    assert_eq!(
        scoring::count(&other, &reads, &index::build(&other)).pairs[0],
        0
    );
    let mut many = vec![seq.to_vec(); 16];
    many.push(seq.repeat(10));
    let alternatives = scoring::count(&many, &reads, &index::build(&many));
    for i in 0..16 {
        assert_eq!(alternatives.coverage[i], solo.coverage[0]);
        assert_eq!(alternatives.pairs[i], solo.pairs[0]);
        assert_eq!(alternatives.depth[i], solo.depth[0]);
    }
    assert_eq!(alternatives.coverage[16], 0);
}

#[test]
fn equal_ranking_scores_prefer_more_breadth_times_pairs() {
    // Same length, so breadth squared times pairs ties at 64 and at 36.
    let stats = |coverage: Vec<usize>, pairs: Vec<usize>| scoring::Statistics {
        depth: vec![],
        pairs,
        coverage,
    };
    let contigs = vec![vec![b'A'; 31]; 2];
    assert_eq!(ranking::best(&contigs, &stats(vec![8, 4], vec![1, 4])), 1);
    assert_eq!(ranking::best(&contigs, &stats(vec![2, 3], vec![9, 4])), 0);
}
