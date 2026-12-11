use super::collect;

/// One indexed pair chunk: original mates at positions 0 and 2, with
/// placeholder reverse complements the sampled walk never visits.
fn pair(first: &[u8], second: &[u8]) -> Vec<Vec<u8>> {
    vec![
        first.to_vec(),
        vec![b'T'; 150],
        second.to_vec(),
        vec![b'T'; 150],
    ]
}

/// Deterministic ACGT reads with no sampled k-mer repeated within a pair,
/// so every support value below is exactly the molecule/read formula.
fn reads(seed: &mut u64) -> (Vec<u8>, Vec<u8>) {
    let next = |s: &mut u64| {
        *s ^= *s << 13;
        *s ^= *s >> 7;
        *s ^= *s << 17;
        *s
    };
    let read = |s: &mut u64| (0..150).map(|_| b"ACGT"[(next(s) % 4) as usize]).collect();
    (read(seed), read(seed))
}

fn seqs(pairs: &[(&[u8], &[u8])]) -> Vec<Vec<u8>> {
    pairs.iter().flat_map(|(a, b)| pair(a, b)).collect()
}

#[test]
fn singleton_molecule_is_solid_at_one_unit() {
    let (a, b) = reads(&mut 17391);
    let counts = collect(&seqs(&[(&a, &b)]), &["M1".to_owned()], false);
    assert!(counts.len() > 10);
    assert!(counts.values().all(|&n| n == 15), "{counts:?}");
}

#[test]
fn two_molecules_supporting_one_kmer_count_twice() {
    let (a, b) = reads(&mut 99991);
    let both = seqs(&[(&a, &b), (&a, &b)]);
    let counts = collect(&both, &["M1".to_owned(), "M2".to_owned()], false);
    assert!(counts.values().all(|&n| n == 30), "{counts:?}");
}

#[test]
fn amplified_copies_add_reads_not_molecules() {
    let (a, b) = reads(&mut 424243);
    let many: Vec<(&[u8], &[u8])> = (0..20).map(|_| (a.as_slice(), b.as_slice())).collect();
    let umis = vec!["M1".to_owned(); 20];
    let counts = collect(&seqs(&many), &umis, false);
    assert!(counts.values().all(|&n| n == 20), "{counts:?}");
}

#[test]
fn both_mates_emitting_once_counts_one_molecule() {
    let (a, _) = reads(&mut 77777);
    let counts = collect(&seqs(&[(&a, &a)]), &["M1".to_owned()], false);
    assert!(counts.values().all(|&n| n == 15), "{counts:?}");
}
