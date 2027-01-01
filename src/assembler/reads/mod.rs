mod dna;
mod fastq;
mod index;
mod input;
mod load;
mod overhang;
mod types;
pub(super) use dna::{
    decode, encode, rc, rolling_canonical_kmers, rolling_codes, FastMap, KmerCounts, K,
    MAX_CONTIG_LENGTH, MAX_EXTENSION,
};
pub(super) use index::ReadHits;
pub(super) use input::fasta_seeds;
pub(crate) use types::SHALLOW;
pub(super) use types::{Reads, SeedCounts};
#[cfg(test)]
mod test_input;
#[cfg(test)]
mod test_overhang;
