use super::fixtures::{dna, kept, reads, Mock};
use super::{span::MARGIN, ReadHits, K};

/// A realistic chimera: the flank's own molecule shares the body's first
/// bases for less than `MARGIN` and then goes its own way, so every 31-mer
/// across the join is in the reads, yet no read matches past the shared
/// stretch on the body side. A shared stretch of `MARGIN` or more cannot
/// be told from a true join by single reads.
#[test]
fn chimera_with_every_join_kmer_in_reads_does_not_replace() {
    let (body, flank, own) = (dna(17, 7800), dna(99, 200), dna(7, 300));
    let candidate = [&flank[..], &body].concat();
    for shared in [K + 14, MARGIN - 1, MARGIN + 30] {
        let molecule = [&flank[..], &body[..shared], &own].concat();
        let reads = reads(&[(&molecule, 1), (&body, 1)]);
        let every = candidate.windows(K).all(|w| !reads.hits(w).is_empty());
        assert!(every, "every 31-mer of the candidate is indexed");
        let swapped = kept(&[(&body, 900)]).absorb(&candidate, 900, &reads);
        assert_eq!(swapped, usize::from(shared >= MARGIN), "shared {shared}");
    }
}

/// The end run may reuse a few kept 31-mers, and extension can join two
/// molecules there as well: a contaminant's flank reaches a 40-base copy
/// of a body stretch, and the true end's reads go on from that copy. The
/// join to the body is crossed, but the edges around the copy are not, so
/// no swap. When one molecule holds the whole candidate, every edge is
/// crossed and the run replaces the clipped copy.
#[test]
fn chimera_at_a_kept_stretch_inside_the_run_does_not_replace() {
    let (body, x, z, other) = (dna(17, 7800), dna(99, 120), dna(5, 120), dna(7, 300));
    let stretch = &body[3000..3040];
    let candidate = [&x[..], stretch, &z, &body].concat();
    let contaminant = [&x[..], stretch, &other].concat();
    let end = [&z[..], &body].concat();
    let swaps = |reads: Mock| kept(&[(&body, 900)]).absorb(&candidate, 900, &reads);
    assert_eq!(swaps(reads(&[(&contaminant, 1), (&end, 1)])), 0, "chimera");
    assert_eq!(swaps(reads(&[(&candidate, 1)])), 1, "true end");
}

/// Deep samples are judged on a uniform sample of their reads (see
/// `cross::BUDGET`): a true end still replaces its clipped copy, and a
/// flank that no read joins to the body still does not.
#[test]
fn deep_samples_judge_a_sample_of_reads() {
    let (body, flank) = (dna(17, 7800), dna(99, 200));
    let candidate = [&flank[..], &body].concat();
    let swaps = |molecules: &[(&[u8], usize)]| {
        let reads = reads(&molecules.repeat(6));
        kept(&[(&body, 900)]).absorb(&candidate, 900, &reads)
    };
    assert_eq!(swaps(&[(&candidate, 1)]), 1, "true end");
    assert_eq!(
        swaps(&[(&flank, 1), (&body, 1)]),
        0,
        "no read across the join"
    );
}
