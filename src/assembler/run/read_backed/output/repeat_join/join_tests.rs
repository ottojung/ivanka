//! The terminal-repeat join's choice and cap (output lock, beta.1 sample).
use super::overlap::best_overlap;
use super::trim_repeat;

fn dna(len: usize, mut x: u64) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect()
}

#[test]
fn the_strongest_overlap_is_chosen() {
    // x ends and y starts with four copies of one 100-letter unit, so the
    // 300- and 400-letter overlaps are both exact.
    let repeat = dna(100, 41).repeat(4);
    let x = [dna(1200, 42), repeat.clone()].concat();
    let y = [repeat, dna(1200, 43)].concat();
    assert_eq!(best_overlap(&x, &y), Some((400, 400, 400)));
}

#[test]
fn an_overlap_scoring_exactly_150_is_still_trimmed() {
    // A 300-letter overlap with 225 or 226 agreeing letters: net 150 or 152.
    for (same, trimmed) in [(225, true), (226, false)] {
        let x = dna(1700, 44);
        let mut y = dna(1700, 45);
        for i in 0..300 {
            let a = x[1400 + i];
            y[i] = if i < same {
                a
            } else if a == b'A' {
                b'C'
            } else {
                b'A'
            };
        }
        let mut entries = vec![(">a".to_string(), x), (">b".to_string(), y)];
        trim_repeat(&mut entries);
        let total: usize = entries.iter().map(|(_, s)| s.len()).sum();
        assert_eq!(total == 3400 - 150, trimmed, "{same}");
    }
}
