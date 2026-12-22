use super::fixtures::genomes;
use super::phase_split::pieces;
use super::readers::reads;

#[test]
fn grouped_scan_matches_single_contig_scans() {
    let (a, b, _) = genomes();
    let contig = [a[..1200].to_vec(), b[1200..].to_vec()].concat();
    let data = reads(&[(&a, 30), (&b, 30)]);
    let seqs: [&[u8]; 2] = [&a, &contig];
    let grouped = pieces(&seqs, &data);
    let single: Vec<_> = seqs
        .iter()
        .map(|seq| pieces(&[*seq], &data).pop().expect("one list"))
        .collect();
    assert_eq!(grouped, single, "grouping is a performance bound only");
}

/// Enough contig k-mers to require more than one bounded group: every
/// grouped list must equal the single-contig scan of the same sequence.
#[test]
fn multiple_groups_match_single_contig_scans() {
    let genome = super::fixtures::sequence(10_000, 42);
    let data = reads(&[(&genome, 30)]);
    let contigs: Vec<Vec<u8>> = (0..25).map(|_| genome.clone()).collect();
    let seqs: Vec<&[u8]> = contigs.iter().map(Vec::as_slice).collect();
    let grouped = super::grouping::mapped_many(&seqs, &data);
    for (seq, got) in seqs.iter().zip(grouped) {
        assert_eq!(
            got,
            super::pair_map::mapped(seq, &data),
            "grouping is a performance bound only"
        );
    }
}
