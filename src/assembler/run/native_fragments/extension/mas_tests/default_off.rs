use super::{pair, reads, truth};

fn contains(old: &[u8], seq: &[u8]) -> bool {
    if old.len() > seq.len() {
        return false;
    }
    let reverse = super::super::rc(old);
    seq.windows(old.len())
        .any(|w| w == old || w == reverse.as_slice())
}

/// Default-off: the option-free entry returns exactly the established
/// record-counting evidence path on the same reads and candidates.
#[test]
fn option_off_matches_established_entry() {
    let truth = truth(12345, 270);
    let mut seqs = Vec::new();
    for len in 136..=150 {
        seqs.extend(pair(&truth[..len], &truth[len - 30..270]));
    }
    let reads = reads(seqs);
    let contigs = vec![truth[..150].to_vec()];
    let candidates = vec![(truth[..270].to_vec(), 15)];
    let off = super::super::evidence::eligible(&contigs, &candidates, &reads, None);
    let established = super::super::evidence::eligible_for(&candidates, &reads, |seq| {
        contigs.iter().any(|old| contains(old, seq))
    });
    assert_eq!(off, established);
    assert!(!off.is_empty());
}
