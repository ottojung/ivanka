use super::detect::junction;

fn spans(parts: &[((usize, usize), usize)]) -> Vec<(usize, usize)> {
    parts
        .iter()
        .flat_map(|&(span, n)| std::iter::repeat_n(span, n))
        .collect()
}

#[test]
fn fusion_without_crossing_pairs_is_split() {
    let evidence = spans(&[((100, 900), 500), ((2100, 2900), 500)]);
    assert_eq!(junction(&evidence, 4000), Some(900));
}

#[test]
fn sparse_placement_is_not_a_fusion() {
    let evidence = spans(&[((100, 300), 55), ((900, 1100), 55)]);
    assert_eq!(junction(&evidence, 1200), None);
}

#[test]
fn balanced_flanks_and_narrow_gap_are_required() {
    let unbalanced = spans(&[((100, 900), 900), ((2100, 2900), 100)]);
    assert_eq!(junction(&unbalanced, 4000), None);
    let wide = spans(&[((100, 500), 500), ((3500, 3900), 500)]);
    assert_eq!(junction(&wide, 4000), None);
}
