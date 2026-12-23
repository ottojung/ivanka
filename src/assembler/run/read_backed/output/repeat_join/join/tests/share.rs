use super::{count, entry, joined, mutate, pieces, random, reversed};

#[test]
fn joins_collinear_pieces_of_one_haplotype() {
    let truth = random(1, 4000);
    for second in [pieces(&truth).1, reversed(&pieces(&truth).1)] {
        let entries = joined(&truth, second);
        assert_eq!(entries.len(), 4);
        assert_eq!(entries[3].1, truth);
    }
}
