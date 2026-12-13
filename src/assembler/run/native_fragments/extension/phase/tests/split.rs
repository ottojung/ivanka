use super::enforce::split_list;
use super::fixtures::genomes;
use super::phase_split::pieces;
use super::readers::reads;
use super::{rc, Reads};

fn assert_split(contig: &[u8], data: &Reads) -> usize {
    let pcs = pieces(contig, data);
    assert_eq!(pcs.len(), 2, "composite contig must split once");
    assert_eq!(pcs.concat(), contig, "pieces are exact substrings");
    pcs[0].len()
}

#[test]
fn motivating_composite_splits_at_the_switch() {
    let (a, b, _) = genomes();
    let contig = [a[..1200].to_vec(), b[1200..].to_vec()].concat();
    let data = reads(&[(&a, 30), (&b, 30)]);
    let cut = assert_split(&contig, &data);
    assert!((1150..=1250).contains(&cut), "cut at the switch, got {cut}");
}

#[test]
fn revcomp_composite_splits_at_the_mirrored_switch() {
    let (a, b, _) = genomes();
    let contig = rc(&[a[..1200].to_vec(), b[1200..].to_vec()].concat());
    let data = reads(&[(&a, 30), (&b, 30)]);
    let cut = assert_split(&contig, &data);
    assert!((1150..=1250).contains(&cut), "mirrored cut, got {cut}");
}

#[test]
fn protected_prefix_and_limit_are_respected() {
    let (a, b, _) = genomes();
    let contig = [a[..1200].to_vec(), b[1200..].to_vec()].concat();
    let data = reads(&[(&a, 30), (&b, 30)]);
    let mut kept = vec![contig.clone()];
    split_list(&mut kept, None, &data, 1, 10);
    assert_eq!(kept, vec![contig.clone()], "protected contig untouched");
    let mut split = vec![contig.clone()];
    let parents = split_list(&mut split, None, &data, 0, 10);
    assert_eq!(split.len(), 2, "unprotected composite splits");
    assert_eq!(parents, vec![0, 0], "both pieces share one lineage");
    let mut full = vec![a.clone(), contig.clone()];
    let parents = split_list(&mut full, None, &data, 0, 2);
    assert_eq!(full, vec![a, contig], "no split past the cap");
    assert_eq!(parents, vec![0, 1], "held pieces keep their own lineage");
}
