use super::consolidate_with_seeds;
use super::guard::keys;

pub(super) fn dna(len: usize, salt: u64) -> Vec<u8> {
    let mut state = 0x9e3779b97f4a7c15 ^ salt;
    (0..len)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((state >> 33) & 3) as usize]
        })
        .collect()
}

pub(super) fn entry(seq: Vec<u8>) -> (String, Vec<u8>) {
    (format!(">c{}", seq.len()), seq)
}

#[test]
fn exact_contained_duplicate_is_consolidated() {
    let long = dna(200, 1);
    let short = long[20..120].to_vec();
    let mut entries = vec![entry(long), entry(short)];
    consolidate_with_seeds(&mut entries, &[]);
    assert_eq!(entries.len(), 1);
}

#[test]
fn primary_entry_is_never_removed() {
    let long = dna(200, 2);
    let short = long[20..120].to_vec();
    let mut entries = vec![entry(short), entry(long)];
    consolidate_with_seeds(&mut entries, &[]);
    assert_eq!(entries.len(), 2);
}

#[test]
fn supplied_seed_is_protected_even_when_contained() {
    let long = dna(200, 4);
    let seed = long[40..140].to_vec();
    let mut entries = vec![entry(long), entry(seed.clone())];
    consolidate_with_seeds(&mut entries, &[keys(&seed)]);
    assert_eq!(entries.len(), 2);
}
