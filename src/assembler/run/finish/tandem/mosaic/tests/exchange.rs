use super::{recombine, sequence};

#[test]
fn crossover_joins_the_two_flanks() {
    let prefix = sequence(600, 11);
    let shared = sequence(600, 12);
    let suffix = sequence(600, 13);
    let records = vec![
        (
            "first".to_string(),
            [prefix.clone(), shared.clone()].concat(),
        ),
        ("second".to_string(), [shared, suffix.clone()].concat()),
    ];
    let (out, added) = recombine(records, 16);
    assert!(added >= 1);
    let expected = [prefix, sequence(600, 12), suffix].concat();
    assert!(out.iter().any(|(_, seq, _)| seq == &expected));
}

#[test]
fn an_identical_pair_emits_nothing() {
    let shared = sequence(800, 21);
    let records = vec![("a".to_string(), shared.clone()), ("b".to_string(), shared)];
    let (out, added) = recombine(records, 16);
    assert_eq!(added, 0);
    assert_eq!(out.len(), 2);
}
