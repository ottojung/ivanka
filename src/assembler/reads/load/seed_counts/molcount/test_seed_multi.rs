use super::collect;

/// One indexed pair chunk: original mates at 0 and 2, placeholders between.
fn seqs(first: &[u8], second: &[u8]) -> Vec<Vec<u8>> {
    vec![
        first.to_vec(),
        vec![b'T'; 150],
        second.to_vec(),
        vec![b'T'; 150],
    ]
}

fn read() -> Vec<u8> {
    (0..150).map(|i| b"ACGT"[i % 4]).collect()
}

#[test]
fn single_molecule_emits_no_solid_seed() {
    let read = read();
    let counts = collect(&seqs(&read, &read), &[0], false);
    assert!(counts.is_empty(), "{counts:?}");
}

#[test]
fn two_molecules_keep_the_ordinary_solid_filter() {
    let read = read();
    let mut many = seqs(&read, &read);
    many.extend(seqs(&read, &read));
    let counts = collect(&many, &[0, 1], false);
    assert!(!counts.is_empty());
    assert!(counts.values().all(|&n| n >= 30), "{counts:?}");
}
