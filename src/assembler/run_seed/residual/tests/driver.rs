use super::extend_with;
use super::helpers::{haplotype, pair, reads};

#[test]
fn one_round_recovers_collapsed_haplotype() {
    let majority = haplotype(1, 800);
    let minority = haplotype(2, 800);
    let mut pairs = Vec::new();
    for i in 0..8 {
        let window = i * 50;
        pairs.push(pair(
            &majority[window..window + 150],
            &majority[window + 200..window + 350],
        ));
        pairs.push(pair(
            &minority[window..window + 150],
            &minority[window + 200..window + 350],
        ));
    }
    let all = reads(pairs);
    let mut contigs = vec![majority];
    let mut support = vec![100];
    let mut calls = 0;
    let added = extend_with(&all, &mut contigs, &mut support, 3, |_, c, s| {
        calls += 1;
        c.push(minority.clone());
        s.push(10);
        Ok(())
    })
    .unwrap();
    assert_eq!((added, calls, contigs.len()), (1, 1, 2));
}

#[test]
fn fully_explained_input_stops_before_assembly() {
    let majority = haplotype(1, 800);
    let all = reads(vec![pair(&majority[0..150], &majority[300..450])]);
    let mut contigs = vec![majority];
    let mut support = vec![5];
    let mut calls = 0;
    let added = extend_with(&all, &mut contigs, &mut support, 2, |_, _, _| {
        calls += 1;
        Ok(())
    })
    .unwrap();
    assert_eq!((added, calls), (0, 0));
}
