use super::pair::reconcile;

fn genome(seed: u64, len: usize) -> Vec<u8> {
    let mut state = seed | 1;
    (0..len)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            b"ACGT"[(state & 3) as usize]
        })
        .collect()
}

fn setup(first: Vec<u8>, second: Vec<u8>, plain: Vec<u8>) -> Vec<(String, Vec<u8>, bool)> {
    vec![
        ("p".to_string(), plain, false),
        ("f".to_string(), first, true),
        ("f_tandem".to_string(), second, true),
    ]
}

#[test]
fn half_retained_pair_is_joined() {
    let plain = genome(31, 4000);
    let first = genome(33, 4000);
    let second = plain[..2000].to_vec();
    let mut records = setup(first.clone(), second.clone(), plain);
    reconcile(&mut records, &[(1, 2, 0)]);
    assert_eq!(
        (records[1].0.as_str(), &records[1].1),
        ("f", &[first, second].concat())
    );
}

#[test]
fn overlap_is_not_duplicated() {
    let plain = genome(37, 4000);
    let first = genome(39, 3000);
    let second = plain[..1500].to_vec();
    let mut records = setup(first.clone(), second.clone(), plain);
    reconcile(&mut records, &[(1, 2, 200)]);
    assert_eq!(records[1].1, [first, second[200..].to_vec()].concat());
}

#[test]
fn a_tandem_duplicate_stays_split() {
    let plain = genome(41, 4000);
    let first = genome(43, 4000);
    let second = first[..2000].to_vec();
    let mut records = setup(first, second, plain);
    reconcile(&mut records, &[(1, 2, 0)]);
    assert_eq!(records.len(), 2);
    assert_eq!((records[1].0.as_str(), records[1].1.len()), ("f", 4000));
}
