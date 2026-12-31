use super::kmers::Kmers;
use super::overlap::best_gain;
use super::rc;

fn dna(n: usize, seed: u64) -> Vec<u8> {
    let mut x = seed;
    (0..n)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect()
}

#[test]
fn a_candidate_past_the_primary_end_supplies_its_tail() {
    let genome = dna(1200, 7);
    let primary = genome[100..800].to_vec();
    let candidate = genome[600..1100].to_vec();
    let tail = best_gain(&primary, &[Kmers::new(&candidate)]).unwrap();
    assert_eq!(tail, genome[800..1100].to_vec());
    // The other strand of the candidate serves as well.
    let tail = best_gain(&primary, &[Kmers::new(&rc(&candidate))]).unwrap();
    assert_eq!(tail, genome[800..1100].to_vec());
    // Of two candidates, the longer tail wins.
    let far = Kmers::new(&genome[700..1150]);
    let tail = best_gain(&primary, &[Kmers::new(&candidate), far]).unwrap();
    assert_eq!(tail, genome[800..1150].to_vec());
}

#[test]
fn a_dissimilar_or_short_candidate_adds_nothing() {
    let genome = dna(1200, 11);
    let primary = genome[100..800].to_vec();
    // Ends within the primary: no gain.
    assert!(best_gain(&primary, &[Kmers::new(&genome[500..805])]).is_none());
    // Shares the end 31-mer but differs at every 8th base before it.
    let mut other = genome[600..1100].to_vec();
    for i in (0..160).step_by(8) {
        other[i] = if other[i] == b'A' { b'C' } else { b'A' };
    }
    assert!(best_gain(&primary, &[Kmers::new(&other)]).is_none());
    // An unrelated sequence never anchors.
    assert!(best_gain(&primary, &[Kmers::new(&dna(900, 99))]).is_none());
}

#[test]
fn a_tail_that_repeats_the_primary_is_not_new() {
    let genome = dna(900, 5);
    let around: Vec<u8> = genome[600..]
        .iter()
        .chain(&genome[..400])
        .copied()
        .collect();
    assert!(super::kmers::repeats(&genome, &around[300..]));
    assert!(!super::kmers::repeats(&genome[..600], &genome[600..]));
}
