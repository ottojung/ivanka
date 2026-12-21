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
