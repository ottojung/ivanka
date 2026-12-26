use super::fixtures::{depth, dna, kept};

/// A candidate covering two kept contigs takes the first one's slot and
/// drops the second; an unrelated contig between them stays.
#[test]
fn superset_of_two_kept_contigs_leaves_one() {
    let (genome, other) = (dna(41, 8000), dna(43, 3000));
    let reads = depth(&[(&genome, 40), (&other, 40)]);
    let contigs = [
        (&genome[200..5000], 900),
        (&other[..], 800),
        (&genome[4000..], 700),
    ];
    let mut kept = kept(&contigs);
    assert_eq!(kept.absorb(&genome, 600, &reads), 2);
    assert_eq!(kept.seqs, vec![genome, other]);
    assert_eq!(kept.support, vec![900, 800]);
}

/// The slot keeps the strongest support of the walks it now stands for.
#[test]
fn support_after_a_swap_is_the_max() {
    let genome = dna(17, 8000);
    let reads = depth(&[(&genome, 40)]);
    for (candidate, slot) in [(400, 900), (1000, 1000)] {
        let mut kept = kept(&[(&genome[200..], 900)]);
        assert_eq!(kept.absorb(&genome, candidate, &reads), 1);
        assert_eq!(kept.support, vec![slot]);
    }
}

/// A flank without reads, with under a quarter of the body's depth, or
/// joined to the body with no read across the join, never wins; nor does a
/// walk with under a quarter of the replaced contig's support.
#[test]
fn unsupported_or_chimeric_flank_does_not_replace() {
    let (body, flank) = (dna(17, 7800), dna(99, 200));
    let candidate = [&flank[..], &body].concat();
    let absorb = |reads, support| kept(&[(&body, 900)]).absorb(&candidate, support, &reads);
    assert_eq!(absorb(depth(&[(&candidate, 40)]), 900), 1, "control");
    assert_eq!(absorb(depth(&[(&candidate, 40)]), 224), 0, "thin walk");
    assert_eq!(absorb(depth(&[(&body, 40)]), 900), 0, "no reads");
    assert_eq!(absorb(depth(&[]), 900), 0, "no evidence at all");
    let low = depth(&[(&candidate, 9), (&body, 40)]);
    assert_eq!(absorb(low, 900), 0, "minority depth");
    let chimera = depth(&[(&flank, 40), (&body, 40)]);
    assert_eq!(absorb(chimera, 900), 0, "no read across the join");
}
