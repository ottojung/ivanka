use super::tiling;
#[test]
fn dense_but_disconnected_regions_are_still_tiled() {
    let sequence = vec![b'A'; 5500];
    let mut depths = vec![8; 5470];
    depths[2600..2770].fill(0);
    assert_eq!(
        tiling::partition(">sample", &sequence, &depths, false).len(),
        3
    );
}

#[test]
fn a_shallow_sample_keeps_a_gapped_contig_whole() {
    let sequence = vec![b'A'; 5500];
    let mut depths = vec![8; 5470];
    depths[2600..2770].fill(0);
    let contigs = tiling::partition(">sample", &sequence, &depths, true);
    assert_eq!(contigs.len(), 1);
    assert_eq!(contigs[0].1, sequence);
}
