use super::detect::{junction, repeated};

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

fn pseudo(seed: u64, n: usize) -> Vec<u8> {
    let mut x = seed;
    (0..n)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect()
}

#[test]
fn distinct_flanks_are_not_repeats() {
    assert!(!repeated(&pseudo(1, 800), &pseudo(2, 2000)));
}

#[test]
fn concatemer_flank_is_a_repeat() {
    let unit = pseudo(3, 1500);
    let long = [unit.as_slice(), unit.as_slice()].concat();
    assert!(repeated(&unit[200..900], &long));
}
