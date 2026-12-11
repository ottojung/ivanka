#[cfg(feature = "umi-molecule-experiment")]
use super::choose::molecule::choose_extension_molecules;
use super::choose::{choose_extension, choose_extension_forked};

mod basic;
#[cfg(feature = "umi-molecule-experiment")]
mod molecule;
mod oracle;
mod randomized;
