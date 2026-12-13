use super::choose_extension_molecules;

fn mixed_overhangs() -> (Vec<Vec<u8>>, Vec<u32>) {
    let mut overhangs = vec![b"ACGT".to_vec(); 5];
    overhangs.extend(vec![b"ACGTA".to_vec(); 5]);
    overhangs.extend(vec![b"CCGT".to_vec(); 1]);
    overhangs.extend(vec![b"CCGTA".to_vec(); 1]);
    overhangs.extend(vec![b"CCGTAC".to_vec(); 1]);
    let molecules = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 2, 3, 4];
    (overhangs, molecules.to_vec())
}

#[cfg(feature = "umi-molecule-majority")]
#[test]
fn molecule_majority_prefers_more_molecules_over_more_copies() {
    let (overhangs, molecules) = mixed_overhangs();
    let (seq, _) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert_eq!(seq[0], b'C');
}

#[cfg(not(feature = "umi-molecule-majority"))]
#[test]
fn read_majority_prefers_more_copies_without_the_experiment() {
    let (overhangs, molecules) = mixed_overhangs();
    let (seq, _) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert_eq!(seq[0], b'A');
}

#[cfg(feature = "umi-molecule-majority")]
#[test]
fn molecule_majority_follows_reads_when_molecule_counts_tie() {
    let overhangs = [
        b"ACGT".to_vec(),
        b"ACGTA".to_vec(),
        b"ACGTAC".to_vec(),
        b"CCGT".to_vec(),
        b"CCGTA".to_vec(),
    ];
    let molecules = [0, 1, 2, 3, 4];
    let (seq, _) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert_eq!(seq[0], b'A');
}
