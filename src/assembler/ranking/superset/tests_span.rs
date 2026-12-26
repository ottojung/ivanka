use super::fixtures::{dna, kept, reads};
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
