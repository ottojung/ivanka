use super::Tally;

#[test]
fn tally_counts_rank_and_support() {
    let mut tally = Tally::new();
    tally.observe(b"ACGT", 7, 0);
    tally.observe(b"ACGT", 7, 0);
    tally.observe(b"GCGT", 8, 0);
    assert_eq!(tally.counts, [2, 0, 1, 0]);
    assert_eq!(tally.rank(), (0, 1));
    assert_eq!(tally.support(0), 15);
}
