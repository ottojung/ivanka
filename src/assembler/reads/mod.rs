mod dna;
mod fastq;
mod index;
mod input;
mod load;
mod overhang;
mod types;
pub(super) use dna::{
    decode, encode, rc, rolling_canonical_kmers, K, MAX_CONTIG_LENGTH, MAX_EXTENSION,
};
pub(super) use input::fasta_seeds;
pub(super) use types::Reads;
#[cfg(test)]
pub(crate) fn from_sequences(seqs: Vec<Vec<u8>>) -> Reads {
    let max = seqs.iter().map(Vec::len).max().unwrap_or(0);
    let index = index::build_index(&seqs);
    Reads {
        seqs,
        index,
        seed_counts: Default::default(),
        max_read_len: max,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    }
}
#[cfg(test)]
mod test_input;
#[cfg(test)]
mod test_overhang;
