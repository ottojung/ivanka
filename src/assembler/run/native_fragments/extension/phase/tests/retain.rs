use super::fixtures::genomes;
use super::phase_split::retain;
use super::readers::reads;
use super::Reads;

fn retained(contig: &[u8], candidate: Vec<u8>, data: &Reads) -> usize {
    retain(&[contig.to_vec()], &[(candidate, 20)], data).len()
}

#[test]
fn mixed_phase_candidate_is_vetoed() {
    let (a, b, _) = genomes();
    let candidate = [a[..600].to_vec(), b[600..1200].to_vec()].concat();
    let data = reads(&[(&a, 20), (&b, 20)]);
    assert_eq!(retained(&a[..600], candidate, &data), 0);
}

#[test]
fn single_phase_candidate_is_kept() {
    let (a, _, _) = genomes();
    let candidate = a[..1200].to_vec();
    let data = reads(&[(&a, 20)]);
    assert_eq!(retained(&a[..600], candidate, &data), 1);
}

#[test]
fn candidate_without_contained_contig_passes() {
    let (a, _, _) = genomes();
    let data = reads(&[(&a, 20)]);
    assert_eq!(retain(&[], &[(a[..600].to_vec(), 20)], &data).len(), 1);
    assert_eq!(retained(&a[..1200], a[..600].to_vec(), &data), 1);
}
