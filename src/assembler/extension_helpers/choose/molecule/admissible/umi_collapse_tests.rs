use super::umi_collapse::{gate, ABUNDANCE_RATIO};
use super::COPY_CAP;

fn copies(molecule: u32, at: u64, count: u32) -> Vec<(u32, u64)> {
    vec![(molecule, at); count as usize]
}

fn umis(tokens: &[&str]) -> Vec<String> {
    tokens.iter().map(|token| (*token).to_owned()).collect()
}

#[test]
fn hamming_one_error_split_is_one_amplified_component() {
    // Two ids of one amplified molecule at one coordinate, together past the
    // cap, plus one genuine independent fragment elsewhere.
    let mut placements = copies(0, 10, COPY_CAP);
    placements.extend(copies(1, 10, COPY_CAP / 4));
    placements.extend(copies(2, 11, 1));
    let split = umis(&["AAAAAAAAAAAA", "AAAAAAAAAAAT", "CCCCCCCCCCCC"]);
    assert!(!gate(&placements, &split));
    // Two edits apart is not an error split, so the two abundant ids stay
    // separate and each can pair with the independent fragment.
    let far = umis(&["AAAAAAAAAAAG", "AAAAAAAAAACC", "CCCCCCCCCCCC"]);
    assert!(gate(&placements, &far));
}

#[test]
fn abundance_guard_keeps_similarly_abundant_umis_apart() {
    let mut placements = copies(0, 10, ABUNDANCE_RATIO - 1);
    placements.extend(copies(1, 10, 1));
    placements.extend(copies(2, 11, 1));
    let tokens = umis(&["AAAAAAAAAAAA", "AAAAAAAAAAAT", "CCCCCCCCCCCC"]);
    assert!(gate(&placements, &tokens));
}

#[test]
fn collapse_never_joins_different_coordinates() {
    let mut placements = copies(0, 10, COPY_CAP / 2 + 1);
    placements.extend(copies(1, 11, COPY_CAP / 2 + 1));
    let tokens = umis(&["AAAAAAAAAAAA", "AAAAAAAAAAAT"]);
    assert!(gate(&placements, &tokens));
}

#[test]
fn one_molecule_at_two_coordinates_is_not_independent() {
    let placements = vec![(0, 10), (0, 11)];
    let tokens = umis(&["AAAAAAAAAAAA"]);
    assert!(!gate(&placements, &tokens));
}

#[test]
fn without_umi_tokens_the_ordinary_rule_stands() {
    let mut placements = copies(0, 10, 2);
    placements.extend(copies(1, 11, 2));
    assert!(gate(&placements, &[]));
    let mut same = copies(0, 10, 2);
    same.extend(copies(1, 10, 2));
    assert!(!gate(&same, &[]));
}
