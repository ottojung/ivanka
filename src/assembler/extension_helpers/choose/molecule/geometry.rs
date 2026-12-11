//! Coordinate geometry for multi-molecule admissibility.
//!
//! One molecule vouches for its own fragment, and two molecules at one
//! coordinate are one placement observed twice. Independent fragment
//! evidence therefore needs two distinct molecules observed at distinct
//! coordinates. This is a conservative admissibility filter, not a proof of
//! haplotype independence.

/// True when the support contains two observations with both a different
/// molecule and a different coordinate.
pub(super) fn admissible(support: &[(u32, u64)]) -> bool {
    #[cfg(feature = "umi-multimolecule-coordinate-experiment")]
    {
        return support.iter().enumerate().any(|(i, &(molecule, at))| {
            support[i + 1..]
                .iter()
                .any(|&(other, there)| molecule != other && at != there)
        });
    }
    #[cfg(not(feature = "umi-multimolecule-coordinate-experiment"))]
    {
        let _ = support;
        true
    }
}

#[cfg(all(test, feature = "umi-multimolecule-coordinate-experiment"))]
mod tests {
    use super::admissible;

    #[test]
    fn one_molecule_never_qualifies_even_at_many_coordinates() {
        assert!(!admissible(&[(3, 10), (3, 20)]));
        assert!(!admissible(&[(3, 10)]));
        assert!(!admissible(&[]));
    }

    #[test]
    fn two_molecules_at_one_coordinate_do_not_qualify() {
        assert!(!admissible(&[(3, 10), (4, 10)]));
        assert!(!admissible(&[(3, 10), (4, 10), (5, 10)]));
    }

    #[test]
    fn two_molecules_at_distinct_coordinates_qualify() {
        assert!(admissible(&[(3, 10), (4, 11)]));
        assert!(admissible(&[(3, 10), (4, 10), (4, 11)]));
    }
}
