use super::*;

#[test]
fn suffix_views_survive_cache_eviction_and_preserve_oriented_identity() {
    let contig = b"ACGT".repeat(30);
    let mut read = contig.clone();
    read.extend_from_slice(b"TG");
    let seqs = vec![vec![b'N'; read.len()], read.clone(), read.clone()];
    let reads = Reads {
        index: super::super::build_index(&seqs),
        max_read_len: read.len(),
        seqs,
        seed_counts: Default::default(),
        overhang_cache: Default::default(),
        molecules: Vec::new(),
        molecule_umis: Vec::new(),
        overlength_rejections: Default::default(),
    };
    let hit = reads.cached_overhangs(&contig);
    assert_eq!(
        hit.as_ref(),
        &[
            Overhang {
                read: 1,
                start: 120
            },
            Overhang {
                read: 2,
                start: 120
            }
        ]
    );
    let (suffixes, ids) = reads.overhang_view(&hit);
    assert_eq!(suffixes, [b"TG", b"TG"]);
    assert_eq!(ids, [0, 1]);
    assert_eq!(suffixes[0].as_ptr(), reads.seqs[1][120..].as_ptr());
    assert_eq!(suffixes[1].as_ptr(), reads.seqs[2][120..].as_ptr());
    for i in 0..300u32 {
        reads.cached_overhangs(&i.to_le_bytes());
    }
    assert_eq!(suffixes, [b"TG", b"TG"]);
    assert!(!Rc::ptr_eq(&hit, &reads.cached_overhangs(&contig)));
}
