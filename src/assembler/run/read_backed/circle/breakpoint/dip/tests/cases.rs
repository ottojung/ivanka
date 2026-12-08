use super::helpers::{haplotype, reads};
use super::locate;

fn cycle(genome: &[u8]) -> Vec<u8> {
    [&genome[1000..], &genome[..1000], &genome[1000..1300]].concat()
}

#[test]
fn fragment_gap_reopens_a_rotated_cycle_at_the_origin() {
    let genome = haplotype(7, 1700);
    let sequence = cycle(&genome);
    assert_eq!(sequence[..300], sequence[sequence.len() - 300..]);
    let cut = locate(&sequence, 300, &reads(&genome, false)).unwrap();
    assert!(
        (550..=850).contains(&cut),
        "cut {cut} should reopen near 700"
    );
}

#[test]
fn uniform_circular_fragments_leave_no_dip() {
    let genome = haplotype(11, 1700);
    let sequence = cycle(&genome);
    assert_eq!(locate(&sequence, 300, &reads(&genome, true)), None);
}

#[test]
fn genuine_internal_repeat_does_not_create_a_breakpoint() {
    let mut genome = haplotype(29, 2600);
    let source = 300..900;
    let repeat = genome[source.clone()].to_vec();
    genome[1500..2100].copy_from_slice(&repeat);
    let sequence = cycle(&genome);
    assert_eq!(locate(&sequence, 300, &reads(&genome, true)), None);
}
