use super::select_supported_contigs;
#[test]
fn ranking_favors_evidence_density_over_unverified_span() {
    let long = vec![b'A'; 800];
    let short = vec![b'C'; 400];
    let output = select_supported_contigs(vec![long.clone(), short.clone()], vec![90, 80], 1, 0);
    assert_eq!(output, vec![short]);
}

#[test]
fn cap_prefers_read_supported_quality_over_length() {
    let input = vec![vec![b'A'; 900], vec![b'C'; 180], vec![b'T'; 31]];
    let output = select_supported_contigs(input, vec![1, 9, 0], 2, 0);
    assert_eq!(output.len(), 2);
    assert_eq!(output[0].len(), 180);
    assert_eq!(output[1].len(), 900);
}

fn random(len: usize) -> Vec<u8> {
    let mut x = 0x9e3779b97f4a7c15u64;
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

#[test]
fn terminal_extension_replaces_its_shorter_kmer_shadow() {
    let long = random(900);
    let short = long[..870].to_vec();
    let output = select_supported_contigs(vec![short, long.clone()], vec![870, 880], 2, 0);
    assert_eq!(output, vec![long]);
}

#[test]
fn internal_kmer_shadow_does_not_replace_distinct_path() {
    let long = random(900);
    let short = long[15..885].to_vec();
    let output = select_supported_contigs(vec![short.clone(), long], vec![870, 880], 2, 0);
    assert_eq!(output, vec![short]);
}

#[test]
fn terminal_extension_with_less_read_support_is_not_replaced() {
    let long = random(900);
    let short = long[..870].to_vec();
    let output = select_supported_contigs(vec![short.clone(), long], vec![870, 860], 2, 0);
    assert_eq!(output, vec![short]);
}
