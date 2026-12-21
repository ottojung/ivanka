use super::augment::apply;
use super::augment_search::best;
use super::Entry;

fn masks(pairs: &[(u16, usize)]) -> Vec<u16> {
    pairs
        .iter()
        .flat_map(|&(mask, count)| std::iter::repeat_n(mask, count))
        .collect()
}

fn output() -> Vec<Entry> {
    vec![(">primary".to_string(), b"primary".to_vec())]
}

fn contigs() -> Vec<Vec<u8>> {
    vec![b"primary".to_vec(), b"first".to_vec(), b"second".to_vec()]
}

#[test]
fn prefers_two_separately_supported_haplotypes() {
    let ms = masks(&[(0b0001, 5), (0b0010, 100), (0b0100, 100)]);
    assert_eq!(best(&ms, &[true; 3], &[9000; 3], 0), Some((1, 2)));
}

#[test]
fn rejects_a_pair_that_shares_most_pairs() {
    let ms = masks(&[(0b0001, 10), (0b0010, 10), (0b0011, 200)]);
    assert_eq!(best(&ms, &[true; 2], &[9000; 2], 0), None);
}

#[test]
fn appends_pair_members_without_touching_the_selection() {
    let (contigs, output) = (contigs(), output());
    let ms = masks(&[(0b0001, 5), (0b0010, 100), (0b0100, 100)]);
    let mut extras = Vec::new();
    apply(&output, &contigs, &[true; 3], &ms, 0, &mut extras);
    assert_eq!(extras, vec![contigs[1].clone(), contigs[2].clone()]);
    assert_eq!(output.len(), 1);
}

#[test]
fn never_repeats_the_primary_or_an_extra() {
    let (contigs, output) = (contigs(), output());
    let ms = masks(&[(0b0001, 5), (0b0010, 100), (0b0100, 100)]);
    let mut extras = vec![contigs[1].clone()];
    apply(&output, &contigs, &[true; 3], &ms, 0, &mut extras);
    assert_eq!(extras, vec![contigs[1].clone(), contigs[2].clone()]);
    let mut once = Vec::new();
    apply(&output, &contigs, &[true; 3], &ms, 1, &mut once);
    assert!(!once.contains(&contigs[1]));
}
