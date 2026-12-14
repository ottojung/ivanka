use super::{pair, path, run};

#[test]
fn true_diverse_haplotype_is_kept() {
    let major = path(0x71, 310);
    let mut minor = major.clone();
    for pos in [100, 200] {
        minor[pos] = if minor[pos] == b'A' { b'C' } else { b'A' };
    }
    let kept = run(
        vec![major, minor.clone()],
        vec![300, 150],
        2,
        Some(&pair(&minor[50..250])),
    );
    assert_eq!(kept.len(), 2);
}

#[test]
fn absent_reads_fail_open() {
    let (a, b) = (path(0x51, 200), path(0x52, 200));
    let joined = [a.as_slice(), b.as_slice()].concat();
    let kept = run(vec![joined, a, b], vec![150, 100, 100], 3, None);
    assert_eq!(kept.len(), 3);
}

#[test]
fn empty_reads_fail_open() {
    let (a, b) = (path(0x51, 200), path(0x52, 200));
    let joined = [a.as_slice(), b.as_slice()].concat();
    let kept = run(vec![joined, a, b], vec![150, 100, 100], 3, Some(&[]));
    assert_eq!(kept.len(), 3);
}

#[test]
fn no_protected_prefix_is_unchanged() {
    let (a, b) = (path(0x81, 200), path(0x82, 200));
    let kept = run(vec![a, b], vec![100, 100], 0, Some(&pair(&path(0x83, 80))));
    assert_eq!(kept.len(), 2);
}

#[test]
fn uncovered_protected_paths_are_kept() {
    let (a, b) = (path(0x81, 200), path(0x82, 200));
    let kept = run(vec![a, b], vec![100, 100], 2, Some(&pair(&path(0x83, 80))));
    assert_eq!(kept.len(), 2);
}
