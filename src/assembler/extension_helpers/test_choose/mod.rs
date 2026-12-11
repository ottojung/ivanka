#[cfg(feature = "umi-molecule-experiment")]
use super::choose::molecule::choose_extension_molecules;
use super::choose::{choose_extension, choose_extension_forked};

mod basic;
#[cfg(all(
    feature = "umi-molecule-experiment",
    not(feature = "umi-multimolecule-strand-experiment")
))]
mod molecule;
#[cfg(feature = "umi-multimolecule-strand-experiment")]
mod molecule_strand;
mod oracle;
mod randomized;
