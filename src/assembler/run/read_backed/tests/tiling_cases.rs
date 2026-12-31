use super::tiling;
#[test]
fn supported_long_contig_emits_overlapping_cores() {
    let seq = vec![b'G'; 5500];
    let mut depth = vec![8; 5470];
    for start in [400, 2100, 4000] {
        depth[start..start + 110].fill(0);
    }
    let parts = tiling::partition(">sample", &seq, &depth);
    assert_eq!(parts.len(), 3);
    assert_eq!(parts[0].0, ">sample_tile1");
    assert_eq!(parts[0].1.len(), 2346);
    assert_eq!(parts[1].1.len(), 2345);
    assert_eq!(parts[2].1.len(), 1833);
}
#[test]
fn short_or_unsupported_tiles_remain_whole() {
    let seq = vec![b'A'; 4000];
    assert_eq!(tiling::partition(">x", &seq, &vec![0; 3970]).len(), 1);
    assert_eq!(
        tiling::partition(">x", &seq[..1950], &vec![8; 1920]).len(),
        1
    );
}

#[test]
fn continuous_read_supported_genome_is_not_needlessly_fragmented() {
    let sequence = vec![b'A'; 2600];
    let depths = vec![8; 2570];
    let contigs = tiling::partition(">sample", &sequence, &depths);
    assert_eq!(contigs.len(), 1);
    assert_eq!(contigs[0].1, sequence);
}

#[test]
fn dense_but_disconnected_regions_are_still_tiled() {
    let sequence = vec![b'A'; 5500];
    let mut depths = vec![8; 5470];
    depths[2600..2770].fill(0);
    assert_eq!(tiling::partition(">sample", &sequence, &depths).len(), 3);
}

#[test]
fn tiling_is_withheld_only_without_a_100_nt_stretch_under_depth_3() {
    // Exactly 95% of the bases at depth 3 or more, the rest scattered.
    let depth: Vec<u32> = (0..2000).map(|i| if i % 20 == 0 { 0 } else { 3 }).collect();
    assert!(tiling::uniformly_supported(&depth));
    // A stretch of exactly 100 bases at depth 2 is a gap.
    let mut gap = vec![3; 1900];
    gap.extend([2; 100]);
    assert!(!tiling::uniformly_supported(&gap));
}
