use super::fixtures::{pair, reads, sequence};
use super::{point, spans};

// Two flanks joined through one 44 nt copy of a repeat both carry.
fn joined() -> (Vec<u8>, usize) {
    let mut contig = sequence(7, 3000);
    let at = contig.len();
    contig.extend_from_slice(&sequence(19, 44));
    contig.extend_from_slice(&sequence(11, 3000));
    (contig, at)
}

fn tile(genome: &[u8], from: usize, to: usize) -> Vec<[Vec<u8>; 4]> {
    let mut out = Vec::new();
    for _ in 0..6 {
        for start in (from..to.saturating_sub(300)).step_by(7) {
            out.push(pair(genome, start, start + 200));
        }
    }
    out
}

#[test]
fn pairs_stopping_inside_one_repeat_copy_split_there() {
    let (contig, at) = joined();
    // Pairs of the first flank end inside the copy, pairs of the second
    // begin inside it, as when each flank carried its own copy.
    let mut pairs = tile(&contig, 0, at + 44);
    pairs.extend(tile(&contig, at, contig.len()));
    let found = point(&spans(&contig, &reads(pairs)), contig.len()).expect("junction");
    assert!(
        found >= at && found <= at + 44,
        "{found} not inside {at}..{}",
        at + 44
    );
}

#[test]
fn one_genome_bracketed_everywhere_is_left_whole() {
    let (contig, _) = joined();
    let evidence = spans(&contig, &reads(tile(&contig, 0, contig.len())));
    assert_eq!(point(&evidence, contig.len()), None);
}

#[test]
fn sparse_or_one_sided_evidence_is_not_a_junction() {
    let few = vec![(1000, 1400); 999];
    assert_eq!(point(&few, 6000), None);
    let mut lopsided = vec![(100, 400); 4000];
    lopsided.extend(vec![(3100, 3400); 400]);
    assert_eq!(point(&lopsided, 6000), None);
}

#[test]
fn a_pair_spanning_exactly_two_margins_adds_depth_at_its_middle() {
    let profile = super::Profile::new(&[(0, 2 * super::MARGIN)], 200);
    assert_eq!(profile.depth[super::MARGIN], 1);
}
