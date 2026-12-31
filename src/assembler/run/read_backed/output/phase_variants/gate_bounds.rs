//! The two-haplotype gate's length floor at its exact value (output lock, audit B).
use super::gate::full_length;

fn entry(len: usize) -> (String, Vec<u8>) {
    (format!("c{len}"), vec![b'A'; len])
}

fn lens(contigs: &[(String, Vec<u8>)], variants: &[Vec<u8>]) -> Vec<usize> {
    full_length(contigs, variants)
        .iter()
        .map(|s| s.len())
        .collect()
}

#[test]
fn a_contig_of_exactly_four_fifths_counts_as_full_length() {
    let contigs = [entry(1000), entry(800), entry(799)];
    assert_eq!(lens(&contigs, &[]), [1000, 800]);
    // A longer shortest variant sets the floor instead: 4/5 of 1,000 still.
    assert_eq!(lens(&contigs[1..], &[vec![b'A'; 1000]]), [800]);
}
