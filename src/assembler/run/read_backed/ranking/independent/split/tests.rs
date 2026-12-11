use super::detect::junction;

#[test]
fn fusion_without_crossing_pairs_is_split() {
    let spans = [(100, 900), (2100, 2900)]
        .into_iter()
        .flat_map(|span| std::iter::repeat_n(span, 60))
        .collect::<Vec<_>>();
    assert_eq!(junction(&spans, 4000), Some(900));
}

#[test]
fn balanced_flanks_and_narrow_gap_are_required() {
    let mut unbalanced = vec![(100, 900); 90];
    unbalanced.extend(vec![(2100, 2900); 10]);
    assert_eq!(junction(&unbalanced, 4000), None);
    let mut wide = vec![(100, 500); 60];
    wide.extend(vec![(3500, 3900); 60]);
    assert_eq!(junction(&wide, 4000), None);
}
