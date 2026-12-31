//! The terminal-repeat join's limits at their exact values (output lock, audit B).
use super::overlap::best_overlap;
use super::shared::shared_refused;

fn random(len: usize, mut seed: u64) -> Vec<u8> {
    (0..len)
        .map(|_| {
            seed = seed
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(seed >> 33) as usize % 4]
        })
        .collect()
}

/// x's last `len` letters and y's first `len` agree at their first `same`
/// positions and differ at the rest.
fn overlapping(len: usize, same: usize) -> (Vec<u8>, Vec<u8>) {
    let x = random(1700, 3);
    let mut y = random(1700, 5);
    for i in 0..len {
        let a = x[x.len() - len + i];
        y[i] = if i < same {
            a
        } else {
            if a == b'A' {
                b'C'
            } else {
                b'A'
            }
        };
    }
    (x, y)
}

#[test]
fn overlaps_of_up_to_1500_letters_are_found() {
    // 790 of 1,500 or 1,501 letters agree: net score 80 or 79.
    let (x, y) = overlapping(1500, 790);
    assert_eq!(best_overlap(&x, &y), Some((80, 1500, 790)));
    let (x, y) = overlapping(1501, 790);
    assert_eq!(best_overlap(&x, &y), None);
}

#[test]
fn sharing_exactly_one_percent_of_fifteen_letter_words_is_allowed() {
    let x = random(300, 11);
    // y shares one 15-letter word of x among 100 windows (1%), or 99.
    let mut y = random(114, 13);
    y[40..55].copy_from_slice(&x[100..115]);
    for (i, j) in [(39, 99), (55, 115)] {
        y[i] = if x[j] == b'A' { b'C' } else { b'A' };
    }
    assert!(!shared_refused(&x, &y, 0));
    assert!(shared_refused(&x, &y[..113], 0));
    // A shared 14-letter word alone is not a shared word.
    let mut z = y.clone();
    z[54] = if x[114] == b'A' { b'C' } else { b'A' };
    assert!(!shared_refused(&x, &z[..80], 0));
}
