//! Coordinate-scoped UMI-error collapse with an abundance guard.
//!
//! A UMI is copied with its fragment, but the token can acquire an independent
//! sequencing error on some copies. One amplified molecule then appears as
//! several exact-UMI ids at one placement coordinate, each below
//! [`COPY_CAP`], so the ordinary gate can mistake amplification for independent
//! fragment evidence. Two ids whose UMIs differ by one base are a plausible
//! error split; the guard also requires the larger copy count to be at least
//! [`ABUNDANCE_RATIO`] times the smaller, so independently abundant UMIs are
//! not merged merely because they are one edit apart.
//!
//! The collapse is scoped to one placement coordinate: it can only join copies
//! that claim the same fragment end, never evidence at different coordinates.
//! This is a default-off experiment, not a production rule.

use super::cap::COPY_CAP;
use groups::components;

mod components;
mod groups;
mod hamming;

/// Larger-to-smaller copy ratio required before a Hamming-1 pair is treated as
/// one error-split molecule. Fixed in the predeclaration before any case ran.
pub(super) const ABUNDANCE_RATIO: u32 = 3;

/// True when two collapsed components sit at different coordinates, share no
/// molecule, and each stays within [`COPY_CAP`].
pub(super) fn gate(placements: &[(u32, u64)], molecule_umis: &[String]) -> bool {
    let components = components(placements, molecule_umis);
    components.iter().enumerate().any(|(i, left)| {
        left.copies <= COPY_CAP
            && components[i + 1..].iter().any(|right| {
                right.copies <= COPY_CAP
                    && right.at != left.at
                    && right
                        .molecules
                        .iter()
                        .all(|molecule| !left.molecules.contains(molecule))
            })
    })
}
