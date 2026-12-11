use super::replace;
use super::test_support::{attempt, random};

#[test]
fn mosaic_support_gain_does_not_replace_component() {
    let short = random(870);
    let mut long = short.clone();
    long.extend_from_slice(&random(130));
    assert!(!attempt(short, long, 870, 1900));
}

#[test]
fn less_supported_extension_does_not_replace_shadow() {
    let long = random(900);
    assert!(!attempt(long[..870].to_vec(), long, 870, 860));
}

#[test]
fn candidate_shadowed_by_another_retained_path_does_not_replace() {
    let short = random(870);
    let mut long = short.clone();
    long.extend_from_slice(&random(30));
    let mut retained = vec![short.clone(), long.clone()];
    let mut supports = vec![870, 900];
    assert!(!replace(&long, 880, &mut retained, &mut supports));
    assert_eq!(retained, vec![short, long]);
}
