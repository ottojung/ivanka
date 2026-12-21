use super::extend_forked;
use super::fragments::fragments;
use super::mate::haplotypes;
use super::switches::switches;

const COPIES: [(usize, usize); 5] = [(2, 1), (3, 1), (3, 2), (5, 2), (7, 3)];
const STRIDES: [usize; 3] = [10, 20, 40];

fn run(h0: &[u8], h1: &[u8], copies: (usize, usize), stride: usize) -> (Vec<u8>, Option<Vec<u8>>) {
    let reads = fragments(h0, h1, copies, 400, 150, stride);
    let done = extend_forked(h0[..31].to_vec(), &reads, 4, 1);
    (done.seq, done.alternate.map(|(seq, _)| seq))
}

#[test]
fn close_mixture_primary_stays_majority() {
    let (h0, h1, _) = haplotypes(1500, 143);
    for copies in COPIES {
        for stride in STRIDES {
            let (primary, _) = run(&h0, &h1, copies, stride);
            let (switches, minority, decided) = switches(&primary, &h0[..31], &h0, &h1);
            assert_eq!(
                (switches, minority),
                (0, 0),
                "primary copies={copies:?} stride={stride} decided={decided}"
            );
        }
    }
}

/// Reporting matrix for the evidence document: a branch starts at its first
/// fork, so switches and minority calls are counted only from there.
#[test]
fn close_mixture_branch_switch_table() {
    let (h0, h1, _) = haplotypes(1500, 143);
    let mut branches = 0;
    for copies in COPIES {
        for stride in STRIDES {
            let (_, alt) = run(&h0, &h1, copies, stride);
            let table = alt.map(|seq| switches(&seq, &h0[..31], &h0, &h1));
            branches += usize::from(table.is_some());
            eprintln!("MIX copies={copies:?} stride={stride} branch={table:?}");
        }
    }
    assert!(branches > 0, "a close mixture grows a second path");
}
