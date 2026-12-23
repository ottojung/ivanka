use super::{decide, line, summary};

#[test]
fn baseline_false_is_never_selected() {
    assert!(!decide(&summary(50, [1; 50]), false).selected);
}

#[test]
fn baseline_true_and_dominated_is_suppressed() {
    let mut components = vec![840];
    components.extend([1; 20]);
    assert!(!decide(&summary(860, components), true).selected);
}

#[test]
fn baseline_true_and_diverse_is_kept() {
    assert!(decide(&summary(50, [1; 50]), true).selected);
}

#[test]
fn report_line_is_fixed() {
    let support = summary(10, [5, 2, 2, 1]);
    let decision = decide(&support, true);
    assert_eq!(
        line(7, &support, &decision),
        "IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION component=7 pairs=10 fragments=4 copies=5 dominated=true baseline=true selected=false"
    );
}
