use super::fixtures::{depth, dna, kept};
use super::{select_with_read_depth, FastMap, Kept};

/// A full path ranked below its own end-clipped copy replaces that copy:
/// the output keeps one contig and gains the clipped end.
#[test]
fn redundant_path_with_new_end_replaces_its_clipped_copy() {
    let genome = dna(17, 8000);
    let clipped = genome[200..].to_vec();
    let reads = depth(&[(&genome, 40)]);
    let seqs = vec![clipped.clone(), genome.clone()];
    let support = vec![clipped.len(), genome.len() / 2];
    let (out, _) = select_with_read_depth(seqs, support, 4, 0, &FastMap::default(), &reads);
    assert_eq!(out, vec![genome]);
}

/// Seeds stay, and an end under `MIN_NEW` new 31-mers is plain redundant.
#[test]
fn seeds_and_short_ends_are_not_replaced() {
    let genome = dna(17, 8000);
    let reads = depth(&[(&genome, 40)]);
    let mut seed = Kept::default();
    seed.push(genome[200..].to_vec(), 900, true);
    assert_eq!(seed.absorb(&genome, 900, &reads), 0, "seeds stay");
    let short = &genome[200 - super::run::MIN_NEW + 10..];
    assert_eq!(kept(&[(&genome[200..], 900)]).absorb(short, 900, &reads), 0);
}

/// New 31-mers inside the candidate, or spread through it, never qualify,
/// nor does a candidate missing part of the kept contig.
#[test]
fn internal_scattered_or_partial_novelty_does_not_replace() {
    let genome = dna(29, 8000);
    let inner = [&genome[..4000], &dna(5, 150), &genome[3970..]].concat();
    let mut spread = [&dna(7, 150)[..], &genome].concat();
    for i in (300..7900).step_by(97) {
        spread[i] = if spread[i] == b'A' { b'C' } else { b'A' };
    }
    let partial = [&dna(7, 150)[..], &genome[..7000]].concat();
    for candidate in [inner, spread, partial] {
        let reads = depth(&[(&candidate, 40), (&genome, 40)]);
        assert_eq!(kept(&[(&genome, 900)]).absorb(&candidate, 900, &reads), 0);
    }
}
