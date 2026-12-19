use super::*;

fn next(state: &mut u64) -> u64 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    *state
}

/// Grow at either end by random amounts, sometimes copying an interior tract
/// to the new left or right end, and compare every answer with a full rescan.
#[test]
fn incremental_cycle_scan_matches_full_rescan() {
    let (mut hits, mut prepended_hits) = (0, 0);
    for trial in 0..300u64 {
        let mut state = 0x1234_5678_9abc_def0u64 ^ trial.wrapping_mul(0x9e37_79b9_7f4a_7c15);
        let mut seq = Vec::new();
        let mut tracker = CycleTracker::new();
        for step in 0u32..160 {
            let len = 1 + (next(&mut state) % 120) as usize;
            let mut chunk: Vec<u8> = (0..len)
                .map(|_| match next(&mut state) % 400 {
                    0 => b'N',
                    r => b"ACGT"[(r & 3) as usize],
                })
                .collect();
            let copy = seq.len() > 3000 && next(&mut state).is_multiple_of(23);
            if copy {
                let at = (next(&mut state) as usize) % (seq.len() - 700);
                chunk = seq[at..at + 520 + (next(&mut state) % 150) as usize].to_vec();
            }
            let left = !trial.is_multiple_of(3) && next(&mut state).is_multiple_of(3);
            let n = if left { chunk.len() } else { 0 };
            if left {
                chunk.extend_from_slice(&seq);
                seq = chunk;
            } else {
                seq.extend_from_slice(&chunk);
            }
            let full = cycle_end(&seq, 31, encode);
            let incremental = tracker.check(&seq, 31, encode, n);
            assert_eq!(incremental, full, "trial={trial} step={step}");
            if full.is_some() {
                hits += 1;
                prepended_hits += usize::from(left);
                break;
            }
        }
    }
    assert!(
        hits > 50 && prepended_hits > 10,
        "hits={hits} prepended={prepended_hits}"
    );
}
