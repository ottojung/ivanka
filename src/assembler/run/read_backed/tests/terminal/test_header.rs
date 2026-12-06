use super::{from_sequences, output, K};
#[test]
fn emitted_header_reports_the_trimmed_sequence_length() {
    let prefix = vec![b'A'; 350];
    let middle = vec![b'C'; 1800];
    let tail = vec![b'G'; 350];
    let contig = [prefix.clone(), middle.clone()].concat();
    let contig = [contig.clone(), prefix.clone()].concat();
    let contig = [contig.clone(), tail.clone()].concat();
    let original = contig.len();
    let offset = prefix.len() + middle.len();
    let reads = from_sequences(vec![contig[offset - 60..offset + 60].to_vec()]);
    let reads = from_sequences(vec![
        reads.seqs[0].clone(),
        contig[offset + 350 - 60..offset + 350 + 60].to_vec(),
    ]);
    let depth = vec![8; original - K + 1];
    let parts = output::select(0, &contig, &depth, &reads);
    assert_eq!(parts.len(), 1);
    assert_eq!(parts[0].1.len(), original - prefix.len());
    assert!(parts[0].0.contains(&format!("len={}", parts[0].1.len())));
    assert!(!parts[0].0.contains(&format!("len={original}")));
}
