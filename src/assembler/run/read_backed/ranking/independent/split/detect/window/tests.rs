use super::{junction, point_junction};

fn spans(parts: &[((usize, usize), usize)]) -> Vec<(usize, usize)> {
    parts
        .iter()
        .flat_map(|&(span, n)| std::iter::repeat_n(span, n))
        .collect()
}

#[test]
fn overlapping_unbridged_flanks_require_window_evidence() {
    let mut pairs = spans(&[
        ((100, 900), 400),
        ((700, 1200), 100),
        ((1100, 1600), 100),
        ((1500, 2300), 400),
    ]);
    assert_eq!(point_junction(&pairs, 2400), None);
    assert_eq!(junction(&pairs, 2400, 150), Some(1150));
    pairs.push((1000, 1300));
    assert_eq!(junction(&pairs, 2400, 150), None);
}

#[test]
fn window_evidence_requires_both_outer_populations() {
    let edge = spans(&[((100, 600), 50), ((700, 1500), 500), ((1300, 2300), 500)]);
    assert_eq!(junction(&edge, 2400, 150), None);
    assert_eq!(junction(&edge[..999], 2400, 150), None);
    assert_eq!(junction(&edge, 2400, 0), None);
}
