use super::Rule;
use super::{matching_suffix, THIN_WINDOW};

/// A 240 nt overlap whose first 40 bases carry eight errors (an error-rich
/// 3' end deep inside the contig) and whose last THIN_WINDOW bases match.
fn case() -> (Vec<u8>, Vec<u8>) {
    let contig: Vec<u8> = (0..300).map(|i| b"ACGT"[(i * 7 + i / 5) % 4]).collect();
    let mut read = contig[60..].to_vec();
    read.extend_from_slice(b"TTTTGGGG");
    for i in (0..40).step_by(5) {
        read[i] = if read[i] == b'A' { b'C' } else { b'A' };
    }
    (contig, read)
}

#[test]
fn thin_samples_judge_only_the_bases_next_to_the_end() {
    let (contig, read) = case();
    assert!(240 > THIN_WINDOW);
    // Eight errors exceed the whole overlap's six, so only a thin sample
    // takes the read; an exact match never does.
    assert_eq!(
        matching_suffix(&contig, &read, 100, 40, rule(true, false)),
        None
    );
    assert_eq!(
        matching_suffix(&contig, &read, 100, 40, rule(true, true)),
        Some(&b"TTTTGGGG"[..])
    );
    assert_eq!(
        matching_suffix(&contig, &read, 100, 40, rule(false, true)),
        None
    );
}

#[test]
fn errors_next_to_the_end_still_hide_a_read() {
    let (contig, mut read) = case();
    for i in (200..240).step_by(10) {
        read[i] = if read[i] == b'A' { b'C' } else { b'A' };
    }
    assert_eq!(
        matching_suffix(&contig, &read, 100, 40, rule(true, true)),
        None
    );
}

fn rule(tolerant: bool, thin: bool) -> Rule {
    Rule {
        tolerant,
        thin,
        gapped: false,
    }
}
