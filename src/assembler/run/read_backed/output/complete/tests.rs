use super::{entries, Reads};

fn empty_reads() -> Reads {
    Reads {
        seqs: Vec::new(),
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 200,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    }
}

fn grown(seq: Vec<u8>, _reads: &Reads, _cov: usize, _ratio: usize) -> (Vec<u8>, usize) {
    let mut longer = vec![b'T'; 80];
    longer.extend(seq);
    (longer, 9)
}

#[test]
fn completed_variant_is_appended_and_original_kept() {
    let mut output = vec![(">ivanka_1 len=1200".to_owned(), vec![b'A'; 1200])];
    entries(&mut output, &empty_reads(), 16, grown);
    assert_eq!(output[0].1, vec![b'A'; 1200]);
    assert_eq!(output.len(), 2);
    assert_eq!(output[1].1.len(), 1280);
}

#[test]
fn short_gain_is_discarded() {
    let mut output = vec![(">ivanka_1 len=1200".to_owned(), vec![b'A'; 1200])];
    entries(&mut output, &empty_reads(), 16, |seq, _, _, _| (seq, 4));
    assert_eq!(output.len(), 1);
}

#[test]
fn cap_and_fragment_floor_are_respected() {
    let mut full = vec![(">ivanka_1 len=1200".to_owned(), vec![b'A'; 1200])];
    entries(&mut full, &empty_reads(), 1, grown);
    assert_eq!(full.len(), 1);
    let mut short = vec![(">ivanka_1 len=100".to_owned(), vec![b'A'; 100])];
    entries(&mut short, &empty_reads(), 16, grown);
    assert_eq!(short.len(), 1);
}

#[test]
fn reverse_complement_duplicate_is_skipped() {
    let sequence = b"ACGTTGCAAGATCTGACTTAGCGGACTACATGCGTACCCGATTATGACTGGGCCATGCGTC".to_vec();
    let reverse = super::rc(&sequence);
    let mut output = vec![(">ivanka_1 len=60".to_owned(), sequence)];
    entries(&mut output, &empty_reads(), 16, move |_, _, _, _| {
        (reverse.clone(), 8)
    });
    assert_eq!(output.len(), 1);
}
