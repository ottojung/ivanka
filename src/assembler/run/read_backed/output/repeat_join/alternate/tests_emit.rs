use super::append;
use super::tests_fixture::{boundary_reads, contig};

#[test]
fn alternate_is_appended_without_replacing_the_original() {
    let sequence = contig();
    let mut entries = vec![(format!(">base len={}", sequence.len()), sequence.clone())];
    append(&mut entries, &boundary_reads(&sequence, false), 4);
    assert_eq!(entries.len(), 2);
    assert_eq!(entries[0].1, sequence);
    assert_eq!(entries[1].1, sequence[200..]);
}

#[test]
fn cap_prevents_extra_output() {
    let sequence = contig();
    let mut entries = vec![(format!(">base len={}", sequence.len()), sequence.clone())];
    append(&mut entries, &boundary_reads(&sequence, false), 1);
    assert_eq!(entries.len(), 1);
}

#[test]
fn existing_alternate_is_not_duplicated() {
    let sequence = contig();
    let mut entries = vec![
        (format!(">base len={}", sequence.len()), sequence.clone()),
        (">existing".to_owned(), sequence[200..].to_vec()),
    ];
    append(&mut entries, &boundary_reads(&sequence, false), 4);
    assert_eq!(entries.len(), 2);
}
