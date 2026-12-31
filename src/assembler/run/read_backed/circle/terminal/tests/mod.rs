#[cfg(feature = "closed-cycle-linearization-experiment")]
use super::{coverage, linearize};
use super::{evidence, rc, recover_entries, robust, Reads};
mod fixture;
mod mixed;
#[cfg(feature = "closed-cycle-linearization-experiment")]
mod rotation;
use fixture::{library, path};
#[test]
fn only_distinct_agreeing_pair_witnesses_extend_intact_reopened_path() {
    let seq = path(713, 200);
    let tail = path(918, 16);
    let reads = library(&seq, &tail, 0);
    assert_eq!(evidence::next(&seq, &reads).unwrap().as_slice(), tail);
    let entries = vec![("header".into(), seq.clone())];
    assert_eq!(
        recover_entries(entries.clone(), false, &seq, &reads, 216),
        entries
    );
    assert_eq!(
        recover_entries(entries.clone(), true, &seq, &reads, 215),
        entries
    );
    assert_eq!(
        recover_entries(entries, true, &seq, &reads, 216)[0].1,
        [seq.clone(), tail.clone()].concat()
    );
    assert!(evidence::next(&seq, &library(&seq, &tail, 1)).is_none());
    assert!(evidence::next(&seq, &library(&seq, &tail, 2)).is_none());
}

#[test]
fn the_end_anchor_is_64_letters() {
    // The last 63 letters also occur at 20, the last 64 only once.
    let mut seq = path(713, 200);
    let end = seq[137..].to_vec();
    seq[20..83].copy_from_slice(&end);
    seq[19] = if seq[136] == b'A' { b'C' } else { b'A' };
    let tail = path(918, 16);
    assert_eq!(
        evidence::next(&seq, &library(&seq, &tail, 0))
            .unwrap()
            .as_slice(),
        tail
    );
}
