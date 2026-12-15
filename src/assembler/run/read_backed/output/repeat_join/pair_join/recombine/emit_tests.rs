use super::emit::variants;
use super::tests::piece;
use super::Entry;

fn entries(seqs: &[Vec<u8>]) -> Vec<Entry> {
    seqs.iter()
        .enumerate()
        .map(|(i, s)| (format!(">ivanka_{} len={}", i + 1, s.len()), s.clone()))
        .collect()
}

#[test]
fn variants_append_both_directions_without_displacing_entries() {
    let (secondary, primary) = (piece(713, 1200), piece(991, 1100));
    let mut selected = entries(&[primary.clone(), secondary.clone()]);
    variants(&mut selected, &secondary, &primary, 0, &[600], 2);
    assert_eq!(selected.len(), 4);
    assert_eq!(
        (selected[0].1.clone(), selected[1].1.clone()),
        (primary, secondary)
    );
    assert_eq!(selected[2].1.len(), 1100);
    assert_eq!(selected[3].1.len(), 1200);
    assert!(selected[2].0.starts_with(">ivanka_recombine_600 "));
}

#[test]
fn single_entry_and_duplicate_variant_are_unchanged() {
    let (secondary, primary) = (piece(713, 1200), piece(991, 1100));
    let mut single = entries(&[primary.clone()]);
    super::augment(&mut single, 1);
    assert_eq!(single.len(), 1);
    let joined: Vec<u8> = [&secondary[..600], &primary[..]].concat();
    let mut present = entries(&[primary.clone(), secondary.clone(), joined.clone()]);
    variants(&mut present, &secondary, &primary, 0, &[600], 3);
    assert_eq!(present.iter().filter(|(_, s)| s == &joined).count(), 1);
}
