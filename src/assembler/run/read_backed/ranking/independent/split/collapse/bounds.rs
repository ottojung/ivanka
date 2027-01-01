//! The collapsed-repeat split at its exact limits (output lock, audit B).
use super::{point, Profile};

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

#[test]
fn each_pair_counts_once_at_its_start_and_its_end() {
    // starts[i] counts pairs starting at i or later, ends[i] those ending by i;
    // an empty span (3, 3) is left out.
    let p = Profile::new(&[(0, 10), (0, 10), (5, 10), (3, 3)], 20);
    assert_eq!((p.starts[0], p.starts[3], p.starts[6]), (3, 1, 0));
    assert_eq!((p.ends[9], p.ends[10], p.ends[20]), (0, 3, 3));
}
