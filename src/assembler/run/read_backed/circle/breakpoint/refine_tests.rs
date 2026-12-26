use super::refine::refine;
use super::SPAN;

fn dna(seed: u64, length: usize) -> Vec<u8> {
    let mut state = seed.wrapping_mul(0x9e3779b97f4a7c15) | 1;
    (0..length)
        .map(|_| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[((state >> 33) & 3) as usize]
        })
        .collect()
}

/// A linear genome `flank + R + body + R` walked into the cycle `R + body`:
/// only windows joining the body's end, R and the body's start lack reads.
#[test]
fn dip_near_a_short_terminal_repeat_moves_into_the_repeat() {
    let (flank, repeat, body) = (dna(3, 500), dna(5, 43), dna(7, 4000));
    let genome = [&flank[..], &repeat, &body, &repeat].concat();
    let present = |w: &[u8]| genome.windows(SPAN).any(|g| g == w);
    let core = [&repeat[..], &body].concat();
    let cut = refine(&core, core.len() - 20, present);
    assert!(
        cut < repeat.len(),
        "cut {cut} should fall inside the repeat"
    );
    let linear = [&core[cut..], &core[..cut]].concat();
    assert!(present(&linear[..SPAN]) && present(&linear[linear.len() - SPAN..]));
}

#[test]
fn fully_supported_neighbourhood_keeps_the_dip() {
    let body = dna(11, 4000);
    let doubled = [&body[..], &body].concat();
    let present = |w: &[u8]| doubled.windows(SPAN).any(|g| g == w);
    assert_eq!(refine(&body, 1234, present), 1234);
}
