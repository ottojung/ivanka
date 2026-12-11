use super::test_support::{attempt, random, reverse_complement};

#[test]
fn terminal_prefix_extension_replaces_shadow() {
    let long = random(900);
    assert!(attempt(long[..870].to_vec(), long, 870, 880));
}

#[test]
fn reverse_oriented_terminal_extension_replaces_shadow() {
    let long = random(900);
    assert!(attempt(reverse_complement(&long[30..]), long, 870, 880));
}

#[test]
fn internal_insertion_does_not_replace_shadow() {
    let base = random(870);
    let mut long = base[..400].to_vec();
    long.extend_from_slice(&random(20));
    long.extend_from_slice(&base[400..]);
    assert!(!attempt(base, long, 870, 880));
}
