use super::{dominated, summary};

#[test]
fn jackpot_model_is_dominated() {
    let mut components = vec![840];
    components.extend([1; 20]);
    assert!(dominated(&summary(860, components)));
}

#[test]
fn diverse_haplotypes_are_not_dominated() {
    assert!(!dominated(&summary(50, [1; 50])));
}

#[test]
fn repeats_are_dominated() {
    assert!(dominated(&summary(200, [200])));
}

#[test]
fn empty_is_not_dominated() {
    assert!(!dominated(&summary(0, std::iter::empty())));
}

#[test]
fn exact_half_share_is_dominated() {
    assert!(dominated(&summary(10, [5, 2, 2, 1])));
}

#[test]
fn just_below_half_share_is_not_dominated() {
    assert!(!dominated(&summary(11, [5, 2, 2, 2])));
}

#[test]
fn three_fragments_are_dominated() {
    assert!(dominated(&summary(100, [98, 1, 1])));
}

#[test]
fn four_balanced_fragments_are_not_dominated() {
    assert!(!dominated(&summary(100, [25, 25, 25, 25])));
}
