use super::helpers::{entry, joined, mutate, pieces, random, reversed};
use super::join_collinear;

fn count_max(mut entries: Vec<(String, Vec<u8>)>, max: usize) -> usize {
    join_collinear(&mut entries, max);
    entries.len()
}

#[test]
fn joins_collinear_pieces_of_one_haplotype() {
    let truth = random(1, 4000);
    for second in [pieces(&truth).1, reversed(&pieces(&truth).1)] {
        let entries = joined(&truth, second);
        assert_eq!(entries.len(), 4);
        assert_eq!(entries[3].1, truth);
    }
}

#[test]
fn refuses_shared_repeat() {
    let repeat = random(3, 1200);
    let mut x = random(4, 800);
    x.extend_from_slice(&repeat);
    let mut y = repeat.clone();
    y.extend_from_slice(&random(5, 800));
    let mut z = random(6, 700);
    z.extend_from_slice(&repeat);
    z.extend_from_slice(&random(7, 700));
    assert_eq!(count_max(vec![entry(x), entry(y), entry(z)], 16), 3);
}

#[test]
fn refuses_short_and_diverged_overlaps() {
    let truth = random(8, 3000);
    let witness = entry(mutate(&truth, 17));
    let left = entry(truth[..1800].to_vec());
    let short = vec![left.clone(), entry(truth[1400..].to_vec()), witness.clone()];
    assert_eq!(count_max(short, 16), 3);
    let bad = vec![left, entry(mutate(&truth[1400..], 9)), witness];
    assert_eq!(count_max(bad, 16), 3);
}

#[test]
fn refuses_duplicates_and_respects_limit() {
    let x = random(9, 3000);
    let witness = entry(mutate(&x, 17));
    let duplicates = vec![entry(x.clone()), entry(mutate(&x, 300)), witness.clone()];
    assert_eq!(count_max(duplicates, 16), 3);
    let limited = vec![
        entry(x[..2000].to_vec()),
        entry(x[1000..].to_vec()),
        witness,
    ];
    assert_eq!(count_max(limited, 3), 3);
}
