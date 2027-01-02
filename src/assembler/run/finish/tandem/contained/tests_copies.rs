use super::copies::{copied, thin};
use super::tests::{genome, masks};

/// `seq` with every `step`-th base changed.
fn mutate(seq: &[u8], step: usize) -> Vec<u8> {
    let swap = |b: u8| if b == b'A' { b'C' } else { b'A' };
    let at = |(i, &b): (usize, &u8)| if i % step == 0 { swap(b) } else { b };
    seq.iter().enumerate().map(at).collect()
}

#[test]
fn two_copies_of_one_strain_share_their_words_and_two_strains_do_not() {
    let a = genome(6000, 11);
    let copy = mutate(&a, 400);
    let other = mutate(&a, 25);
    let c = copied(&[&a, &copy, &other]);
    assert!(c[0][1] && c[1][0]);
    assert!(!c[0][2] && !c[2][0] && !c[1][2]);
}

#[test]
fn the_copy_that_explains_fewer_pairs_on_its_own_goes() {
    let c = vec![
        vec![false, true, false],
        vec![true, false, false],
        vec![false, false, false],
    ];
    let m = masks(&[(0b011, 100), (0b001, 30), (0b010, 10), (0b100, 50)]).unwrap();
    let mut keep = vec![true; 3];
    thin(&c, &m, &mut keep);
    assert_eq!(keep, [true, false, true]);
    let m = masks(&[(0b011, 100), (0b001, 10), (0b010, 30), (0b100, 50)]).unwrap();
    let mut keep = vec![true; 3];
    thin(&c, &m, &mut keep);
    assert_eq!(keep, [false, true, true]);
}

#[test]
fn distinct_strains_all_stay() {
    let c = vec![vec![false; 2]; 2];
    let m = masks(&[(0b01, 5), (0b10, 1)]).unwrap();
    let mut keep = vec![true; 2];
    thin(&c, &m, &mut keep);
    assert_eq!(keep, [true, true]);
}
