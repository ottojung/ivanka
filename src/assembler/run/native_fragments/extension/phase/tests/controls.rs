use super::fixtures::genomes;
use super::phase_split::pieces;
use super::readers::{discordant, reads, sparse};
use super::Reads;

fn assert_unchanged(contig: &[u8], data: &Reads) {
    assert_eq!(
        pieces(&[contig], data).pop().expect("one list"),
        vec![contig.to_vec()]
    );
}

#[test]
fn clonal_contig_is_unchanged() {
    let (a, _, _) = genomes();
    assert_unchanged(&a, &reads(&[(&a, 30)]));
}

#[test]
fn discordant_pairs_do_not_split() {
    let (a, b, _) = genomes();
    let contig = [a[..1200].to_vec(), b[1200..].to_vec()].concat();
    assert_unchanged(&contig, &discordant(&a));
}

#[test]
fn minority_pure_contig_is_unchanged() {
    let (a, b, _) = genomes();
    assert_unchanged(&a, &reads(&[(&a, 30), (&b, 240)]));
}

#[test]
fn related_complex_mosaic_is_unchanged() {
    let (a, _, r) = genomes();
    let contig = [a[..1200].to_vec(), r[1200..].to_vec()].concat();
    assert_unchanged(&contig, &reads(&[(&a, 30), (&r, 30)]));
}

#[test]
fn low_depth_composite_is_unchanged() {
    let (a, b, _) = genomes();
    let contig = [a[..1200].to_vec(), b[1200..].to_vec()].concat();
    let mut data = sparse(&a, &[700, 800, 900, 1000]);
    data.seqs.extend(sparse(&b, &[700, 800, 900, 1000]).seqs);
    assert_unchanged(&contig, &data);
}
