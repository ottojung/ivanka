#[cfg(feature = "umi-molecule-experiment")]
use super::choose_extension_molecules;

#[cfg(feature = "umi-molecule-experiment")]
#[cfg(not(feature = "umi-multimolecule-experiment"))]
#[test]
fn one_molecule_vouches_for_its_own_fragment() {
    let overhangs = [b"ACGT".to_vec()];
    let (seq, fork) = choose_extension_molecules(&overhangs, &[7], 4, 1, 100);
    assert_eq!(seq, b"ACGT");
    assert!(fork.is_none());
}

#[cfg(feature = "umi-molecule-experiment")]
#[test]
fn copies_of_one_molecule_count_once_but_agreeing_molecules_add_up() {
    let overhangs = [b"ACGT".to_vec(), b"ACGT".to_vec(), b"ACGT".to_vec()];
    let (seq, _) = choose_extension_molecules(&overhangs, &[0, 0, 0], 4, 1, 100);
    #[cfg(not(feature = "umi-multimolecule-experiment"))]
    assert_eq!(seq, b"ACGT");
    #[cfg(feature = "umi-multimolecule-experiment")]
    assert!(seq.is_empty());
    let (seq, _) = choose_extension_molecules(&overhangs, &[0, 1, 2], 4, 1, 100);
    assert_eq!(seq, b"ACGT");
}

#[cfg(feature = "umi-molecule-experiment")]
#[test]
fn no_extension_without_any_overhang() {
    let empty: [Vec<u8>; 0] = [];
    let (seq, fork) = choose_extension_molecules(&empty, &[], 4, 1, 100);
    assert!(seq.is_empty() && fork.is_none());
}
