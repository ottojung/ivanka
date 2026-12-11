//! Coordinate admissibility at extension-consensus level.
//!
//! The fragment coordinate of a supporting overhang is its matched suffix
//! length, which is the contig-relative alignment start up to the constant
//! contig length. Two molecules at one suffix length are one placement; two
//! molecules at different suffix lengths are distinct fragment evidence.

#[cfg(feature = "umi-multimolecule-coordinate-experiment")]
use super::choose_extension_molecules;

#[cfg(feature = "umi-multimolecule-coordinate-experiment")]
#[test]
fn one_molecule_never_extends_even_at_many_coordinates() {
    let overhangs = [b"ACGT".to_vec(), b"ACGTAC".to_vec()];
    let (seq, fork) = choose_extension_molecules(&overhangs, &[7, 7], 4, 1, 100);
    assert!(seq.is_empty(), "{seq:?}");
    assert!(fork.is_none());
}

#[cfg(feature = "umi-multimolecule-coordinate-experiment")]
#[test]
fn two_molecules_at_one_coordinate_do_not_extend() {
    let overhangs = [b"ACGT".to_vec(), b"ACGT".to_vec()];
    let (seq, fork) = choose_extension_molecules(&overhangs, &[0, 1], 4, 1, 100);
    assert!(seq.is_empty(), "{seq:?}");
    assert!(fork.is_none());
}

#[cfg(feature = "umi-multimolecule-coordinate-experiment")]
#[test]
fn two_molecules_at_distinct_coordinates_extend() {
    let overhangs = [b"ACGT".to_vec(), b"ACGTAC".to_vec()];
    let (seq, _) = choose_extension_molecules(&overhangs, &[0, 1], 4, 1, 100);
    assert_eq!(seq, b"ACGT");

    // One molecule at two placements plus a second at one of them is still
    // two molecules at distinct coordinates.
    let overhangs = [b"ACGT".to_vec(), b"ACGT".to_vec(), b"ACGTAC".to_vec()];
    let (seq, _) = choose_extension_molecules(&overhangs, &[0, 1, 1], 4, 1, 100);
    assert_eq!(seq, b"ACGT");
}

#[cfg(feature = "umi-multimolecule-coordinate-experiment")]
#[test]
fn no_extension_without_any_overhang() {
    let empty: [Vec<u8>; 0] = [];
    let (seq, fork) = choose_extension_molecules(&empty, &[], 4, 1, 100);
    assert!(seq.is_empty() && fork.is_none());
}
