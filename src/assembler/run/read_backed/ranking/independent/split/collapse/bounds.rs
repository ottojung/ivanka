//! The collapsed-repeat split at its exact limits (output lock, audit B).
use super::point;

/// Twenty 120-nt pairs (exactly two margins) at every start in `starts`.
fn pairs(starts: std::ops::Range<usize>) -> Vec<(usize, usize)> {
    starts
        .flat_map(|lo| std::iter::repeat_n((lo, lo + 120), 20))
        .collect()
}

#[test]
fn the_shortest_splittable_contig_with_pairs_of_two_margins_splits() {
    // 3,000 nt (two flanks and two windows); one flank's pairs end by 1,499,
    // the other's begin at 1,501, so no pair brackets the middle.
    let mut spans = pairs(0..1380);
    spans.extend(pairs(1501..2881));
    assert_eq!(point(&spans, 3000), Some(1500));
}
