use super::choose;
use super::helpers::{haplotype, reads};

fn cycle(genome: &[u8]) -> Vec<u8> {
    [&genome[1000..], &genome[..1000], &genome[1000..1300]].concat()
}

#[test]
fn zero_budget_keeps_the_center() {
    let genome = haplotype(11, 1700);
    let reads = reads(&genome, true);
    assert_eq!(choose(&cycle(&genome), 0, 550, 850, &reads, 700), 700);
}

#[test]
fn stays_inside_the_dip_and_is_deterministic() {
    let genome = haplotype(7, 1700);
    let reads = reads(&genome, false);
    let cut = choose(&cycle(&genome), 300, 550, 850, &reads, 700);
    assert!((550..=850).contains(&cut));
    assert_eq!(cut, choose(&cycle(&genome), 300, 550, 850, &reads, 700));
}
