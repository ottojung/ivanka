//! A secondary contig that closes on a long terminal repeat.
use super::repair_secondary;
use super::tests::{library, linear};

#[test]
fn a_secondary_closing_on_a_700_letter_repeat_is_reopened() {
    let sequence = linear();
    let reads = library(&sequence);
    let core = [&sequence[1800..], &sequence[..1800]].concat();
    let near = [&core[..], &core[..700]].concat();
    let got = repair_secondary(1, &near, &vec![10; near.len() - 30], &reads);
    // The 4,000-letter genome comes back from 4,700 letters that repeat its start.
    assert_eq!(got.map(|(_, s)| s), Some(sequence));
}
