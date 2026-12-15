use super::dna::{rc, K};
use super::fastq::{mate_headers, FastqSeqReader};
use super::index::build_index;
use super::input::read_open;
use super::types::Reads;
use std::collections::HashMap;
use std::io;

type LoadedPairs = (Vec<Vec<u8>>, usize, Vec<u32>, Vec<String>);
mod pairs;
mod residual;
pub(super) mod seed_counts;
mod umi;
mod validate;
impl Reads {
    #[cfg(test)]
    pub(crate) fn load(fq1: &str, fq2: &str, max_pairs: Option<usize>) -> io::Result<Self> {
        Self::load_for_assembly(fq1, fq2, max_pairs, true)
    }

    pub(crate) fn load_for_assembly(
        fq1: &str,
        fq2: &str,
        max_pairs: Option<usize>,
        audit: bool,
    ) -> io::Result<Self> {
        let (seqs, pairs, molecules, molecule_umis) = pairs::parse_pairs(fq1, fq2, max_pairs)?;
        let seed_counts = umi::seed_counts(&seqs, audit, &molecules);
        eprintln!(
            "building index for {} read pairs ({} oriented sequences)",
            pairs,
            seqs.len()
        );
        let max_read_len = seqs.iter().map(Vec::len).max().unwrap_or(0);
        let index = build_index(&seqs);
        eprintln!(
            "index built: {} keys, {} distinct sampled seed kmers",
            index.len(),
            seed_counts.len()
        );
        Ok(Self {
            seqs,
            index,
            seed_counts,
            max_read_len,
            molecules,
            molecule_umis,
            overhang_cache: Default::default(),
            overlength_rejections: Default::default(),
        })
    }
}
