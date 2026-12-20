use super::choose_extension_molecules;

#[test]
fn one_molecule_never_qualifies_even_at_many_placements() {
    let overhangs = [b"ACGT".to_vec(), b"ACGTA".to_vec()];
    let (seq, _) = choose_extension_molecules(&overhangs, &[7, 7], &[], 2, 1, 100);
    if cfg!(feature = "umi-extension-coordinate-sum-experiment") {
        // The coordinate-sum experiment treats distinct coordinates as
        // independent fragment evidence whatever the UMI token.
        assert_eq!(seq, b"ACGT");
    } else {
        assert!(seq.is_empty());
    }
}

#[test]
fn two_molecules_at_one_placement_do_not_qualify() {
    let overhangs = [b"ACGT".to_vec(), b"ACGT".to_vec()];
    let (seq, _) = choose_extension_molecules(&overhangs, &[0, 1], &[], 2, 1, 100);
    if cfg!(feature = "umi-extension-singleton-coordinate") {
        // Two distinct singleton molecules at one coordinate are independent
        // evidence under the singleton-coordinate experiment.
        assert_eq!(seq, b"ACGT");
    } else {
        assert!(seq.is_empty());
    }
}

#[test]
fn two_molecules_at_distinct_placements_extend() {
    let overhangs = [b"ACGT".to_vec(), b"ACGTA".to_vec()];
    let (seq, _) = choose_extension_molecules(&overhangs, &[0, 1], &[], 2, 1, 100);
    assert_eq!(seq, b"ACGT");
}

#[cfg(not(any(feature = "umi-copy-clamp", feature = "umi-copy-extension-clamp")))]
#[test]
fn amplification_dominated_placement_cannot_vouch() {
    // One past the largest predeclared sweep cap, so this holds for every
    // cap build rather than only the primary value.
    let copies = 1025;
    let mut overhangs: Vec<Vec<u8>> = (0..copies).map(|_| b"ACGT".to_vec()).collect();
    let mut molecules = vec![0u32; copies];
    overhangs.push(b"ACGTA".to_vec());
    molecules.push(1);
    let (seq, _) = choose_extension_molecules(&overhangs, &molecules, &[], 2, 1, 100);
    assert!(seq.is_empty());
}

#[test]
fn no_extension_without_any_overhang() {
    let empty: [Vec<u8>; 0] = [];
    let (seq, fork) = choose_extension_molecules(&empty, &[], &[], 4, 1, 100);
    assert!(seq.is_empty() && fork.is_none());
}
