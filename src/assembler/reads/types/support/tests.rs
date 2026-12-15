use super::Reads;
#[cfg(feature = "umi-molecule-experiment")]
use super::SOLID_SUPPORT;
use std::collections::HashSet;

fn reads(molecules: Vec<u32>) -> Reads {
    Reads {
        seqs: Vec::new(),
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 0,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
        molecules,
        molecule_umis: Vec::new(),
    }
}

#[test]
fn one_molecule_is_one_solid_unit_and_reads_never_shrink() {
    let pairs = HashSet::from([3, 4, 9]);
    assert_eq!(reads(Vec::new()).solid_support(&pairs), 3);
    #[cfg(feature = "umi-molecule-experiment")]
    {
        let library = reads(vec![0, 0, 0, 7, 7, 0, 0, 0, 0, 8]);
        assert_eq!(library.solid_support(&pairs), 2 * SOLID_SUPPORT);
        let many: HashSet<u32> = (0..40).collect();
        assert_eq!(reads(vec![0; 40]).solid_support(&many), 40);
    }
}

#[test]
fn no_valid_tokens_yield_no_molecule_ids() {
    assert!(reads(Vec::new()).molecule_ids(&[0, 1]).is_empty());
}

#[cfg(feature = "umi-molecule-experiment")]
#[test]
fn read_ids_address_their_pairs_molecule() {
    let library = reads(vec![5, 9]);
    assert_eq!(library.molecule_ids(&[1]), vec![5]);
    assert_eq!(library.molecule_ids(&[2, 3]), vec![9, 9]);
    assert!(library.molecule_ids(&[4]).is_empty());
    assert_eq!(library.solid_support(&HashSet::from([1])), SOLID_SUPPORT);
    assert_eq!(
        library.solid_support(&HashSet::from([0, 2])),
        2 * SOLID_SUPPORT
    );
}
