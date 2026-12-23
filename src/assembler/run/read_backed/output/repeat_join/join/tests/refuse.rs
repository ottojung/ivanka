use super::{cat, count, entry, mutate, random};

#[test]
fn refuses_shared_repeat() {
    let repeat = random(3, 1200);
    let x = cat(&[&random(4, 800), &repeat]);
    let y = cat(&[&repeat, &random(5, 800)]);
    let z = cat(&[&random(6, 700), &repeat, &random(7, 700)]);
    assert_eq!(count(vec![entry(x), entry(y), entry(z)], 16), 3);
}

#[test]
fn refuses_short_and_diverged_overlaps() {
    let truth = random(8, 3000);
    let witness = entry(mutate(&truth, 17));
    let left = entry(truth[..1800].to_vec());
    let short = vec![left.clone(), entry(truth[1400..].to_vec()), witness.clone()];
    assert_eq!(count(short, 16), 3);
    let bad = vec![left, entry(mutate(&truth[1400..], 9)), witness];
    assert_eq!(count(bad, 16), 3);
}

#[test]
fn refuses_duplicates_and_respects_limit() {
    let x = random(9, 3000);
    let witness = entry(mutate(&x, 17));
    let duplicates = vec![entry(x.clone()), entry(mutate(&x, 300)), witness.clone()];
    assert_eq!(count(duplicates, 16), 3);
    let limited = vec![
        entry(x[..2000].to_vec()),
        entry(x[1000..].to_vec()),
        witness,
    ];
    assert_eq!(count(limited, 3), 3);
}

#[test]
fn refuses_interior_and_truncating_pieces() {
    let t = random(10, 3000);
    let x = cat(&[
        &mutate(&t[300..1500], 50),
        &t[1500..2700],
        &mutate(&t[2700..], 50),
    ]);
    let witness = entry(mutate(&t, 40));
    let interior = vec![entry(x), entry(t.clone()), witness.clone()];
    assert_eq!(count(interior, 16), 3);
    let truncating = vec![entry(t.clone()), entry(t[1200..2500].to_vec()), witness];
    assert_eq!(count(truncating, 16), 3);
}
