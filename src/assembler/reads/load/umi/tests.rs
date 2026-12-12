use super::{counts, finish, note, seed_counts};

fn noted(a: &str, b: &str) -> (Vec<String>, bool) {
    let (mut umis, mut valid) = (Vec::new(), true);
    note(&mut umis, &mut valid, a, b);
    (umis, valid)
}

#[test]
fn agreeing_single_tokens_are_valid() {
    let (umis, valid) = noted("@x 1:N:0:1 UB:Z:AAAA", "@x 2:N:0:1 UB:Z:AAAA");
    assert!(valid);
    assert_eq!(finish(umis, valid), [0]);
}

#[test]
fn equal_tokens_share_one_dense_molecule_id() {
    let (mut umis, mut valid) = (Vec::new(), true);
    for umi in ["CCCC", "AAAA", "CCCC"] {
        let header = format!("@x 1:N:0:1 UB:Z:{umi}");
        note(&mut umis, &mut valid, &header, &header);
    }
    assert!(valid);
    assert_eq!(finish(umis, valid), [0, 1, 0]);
}

#[test]
fn missing_mismatched_or_duplicate_tokens_invalidate() {
    for (a, b) in [
        ("@x 1:N:0:1", "@x 2:N:0:1 UB:Z:AAAA"),
        ("@x 1:N:0:1 UB:Z:AAAA", "@x 2:N:0:1 UB:Z:TTTT"),
        ("@x 1:N:0:1 UB:Z:AAAA UB:Z:AAAA", "@x 2:N:0:1 UB:Z:AAAA"),
        ("@x 1:N:0:1 UB:Z:", "@x 2:N:0:1 UB:Z:"),
    ] {
        let (umis, valid) = noted(a, b);
        assert!(!valid, "{a} {b}");
        assert!(finish(umis, valid).is_empty());
    }
}

#[cfg(not(feature = "fragment-signature-experiment"))]
#[test]
fn empty_tokens_fall_back_to_read_counts() {
    let read: Vec<u8> = (0..150).map(|i| b"ACGT"[i % 4]).collect();
    let seqs = vec![read.clone(), read.clone(), read.clone(), read];
    let fallback = counts::collect(&seqs, false);
    assert_eq!(seed_counts(&seqs, false, &[]), fallback);
}
