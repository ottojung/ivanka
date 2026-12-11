#[cfg(feature = "umi-multimolecule-experiment")]
use super::molecule::choose_extension_molecules;

/// One amplified molecule, however many reads it owns, is never two molecules.
#[cfg(feature = "umi-multimolecule-experiment")]
#[test]
fn clonal_single_molecule_is_not_admissible() {
    let overhangs = vec![b"ACGT".to_vec(); 100];
    let molecules = vec![0u32; 100];
    let (seq, fork) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert!(seq.is_empty() && fork.is_none());
}

/// A dominant amplified molecule plus one agreeing read from another is
/// admissible: read-majority base choice is unchanged.
#[cfg(feature = "umi-multimolecule-experiment")]
#[test]
fn jackpot_dominant_plus_one_molecule_is_admissible() {
    let mut overhangs = vec![b"ACGT".to_vec(); 20];
    overhangs.push(b"ACGT".to_vec());
    let mut molecules = vec![0u32; 20];
    molecules.push(1);
    let (seq, fork) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert_eq!(seq, b"ACGT");
    assert!(fork.is_none());
}

/// Two molecules sharing one coordinate still count as two molecules.
#[cfg(feature = "umi-multimolecule-experiment")]
#[test]
fn coordinate_collision_two_molecules_are_admissible() {
    let overhangs = vec![b"ACGT".to_vec(); 20];
    let molecules: Vec<u32> = (0..20).map(|i| i % 2).collect();
    let (seq, _) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert_eq!(seq, b"ACGT");
}

/// A UMI collision merges two molecules into one id, so the rule refuses it.
#[cfg(feature = "umi-multimolecule-experiment")]
#[test]
fn umi_collision_merged_identity_is_not_admissible() {
    let overhangs = vec![b"ACGT".to_vec(); 20];
    let molecules = vec![0u32; 20];
    let (seq, _) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert!(seq.is_empty());
}

/// A UMI error splits one molecule into two ids; the rule cannot tell and
/// admits it. This is the documented false positive, asserted as it is.
#[cfg(feature = "umi-multimolecule-experiment")]
#[test]
fn umi_error_split_identity_is_admissible_false_positive() {
    let overhangs = vec![b"ACGT".to_vec(); 20];
    let molecules: Vec<u32> = (0..20).map(|i| i % 2).collect();
    let (seq, _) = choose_extension_molecules(&overhangs, &molecules, 4, 1, 100);
    assert_eq!(seq, b"ACGT");
}
