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

#[test]
fn a_reopened_near_cycle_keeps_the_end_that_reads_then_recover() {
    let sequence = linear();
    let reads = library(&sequence);
    // The walk missed the last 300 letters and ran onto its own start, then
    // into 400 letters no read holds, so only the near-cycle repair reopens it.
    let core = [&sequence[1800..3700], &sequence[..1800]].concat();
    let junk: Vec<u8> = sequence[..400].iter().rev().copied().collect();
    let near = [&core[..], &core[..256], &junk[..]].concat();
    let got = repair_secondary(1, &near, &vec![10; near.len() - 30], &reads);
    // Terminal recovery then restores at least 256 of the missing 300 letters
    // from the reads; without them the near-cycle repair keeps nothing.
    let got = got
        .map(|(_, s)| s)
        .expect("the reopened near cycle is kept");
    assert!(got.len() >= 3700 + 256 && sequence.starts_with(&got));
}
