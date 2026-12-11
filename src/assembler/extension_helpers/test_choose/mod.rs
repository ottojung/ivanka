#[cfg(feature = "umi-molecule-experiment")]
use super::choose::molecule::choose_extension_molecules;
use super::choose::{choose_extension, choose_extension_forked};

mod basic;
#[cfg(feature = "umi-molecule-experiment")]
mod molecule;
#[cfg(feature = "umi-multimolecule-coordinate-experiment")]
mod molecule_coordinate;
mod oracle;
mod randomized;
