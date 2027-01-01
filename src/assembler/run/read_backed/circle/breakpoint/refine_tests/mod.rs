mod moves;
mod stays;
use super::locate::locate;
use super::refine::{refine, RADIUS};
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

/// A linear genome `flank + R + body + R` that closed into the cycle
/// `R + body`, rotated so R sits at `at`. Only windows spanning the whole
/// of R with body on both sides lack reads. Returns (core, R start, reads).
fn looped(at: usize) -> (Vec<u8>, usize, impl Fn(&[u8]) -> bool) {
    let (flank, repeat, body) = (dna(3, 500), dna(5, 43), dna(7, 4000));
    let genome = [&flank[..], &repeat, &body, &repeat].concat();
    let cycle = [&repeat[..], &body].concat();
    let shift = cycle.len() - at;
    let core = [&cycle[shift..], &cycle[..shift]].concat();
    (core, at, move |w: &[u8]| {
        genome.windows(SPAN).any(|g| g == w)
    })
}

/// The reopened linear contig starts and ends in read-covered sequence.
fn ends_covered(core: &[u8], cut: usize, present: &impl Fn(&[u8]) -> bool) -> bool {
    let linear = [&core[cut..], &core[..cut]].concat();
    present(&linear[..SPAN]) && present(&linear[linear.len() - SPAN..])
}

#[test]
fn a_cycle_core_of_exactly_2500_letters_may_be_cut() {
    // One run of unsupported windows, starting at 1,200.
    let core = dna(91, 2500);
    let base = core.as_ptr() as usize;
    let present = |w: &[u8]| !(1200..1210).contains(&(w.as_ptr() as usize - base));
    assert!(locate(&core, present).is_some());
    assert!(locate(&core[..2499], present).is_none());
}
