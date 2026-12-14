use super::ranking::classify::{alternate_witnesses, nearest};

fn path(seed: u64, len: usize) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

fn hamming1(seed: u64, len: usize, pos: usize) -> (Vec<u8>, Vec<u8>) {
    let major = path(seed, len);
    let mut minor = major.clone();
    minor[pos] = if major[pos] == b'A' { b'C' } else { b'A' };
    (major, minor)
}

#[test]
fn nearest_reports_hamming_one_and_position() {
    let (major, minor) = hamming1(871, 1000, 500);
    let retained = vec![path(1, 999), major.clone()];
    let (distance, position, prior) = nearest(&minor, &retained);
    assert_eq!((distance, position), (1, 500));
    assert_eq!(prior, Some(major.as_slice()));
}

#[test]
fn nearest_ignores_unequal_lengths() {
    let (major, minor) = hamming1(871, 1000, 5);
    assert_eq!(
        nearest(&minor, &[major[..900].to_vec()]),
        (usize::MAX, 0, None)
    );
}

#[test]
fn alternate_witnesses_count_alt_reads_only() {
    let (major, minor) = hamming1(871, 1000, 500);
    let reads = vec![major[400..600].to_vec(), minor[400..600].to_vec()];
    assert_eq!(alternate_witnesses(&minor, &major, 500, &reads), 1);
}

#[test]
fn no_retained_contig_is_safe() {
    let (_, minor) = hamming1(871, 1000, 5);
    assert_eq!(nearest(&minor, &[]), (usize::MAX, 0, None));
}
