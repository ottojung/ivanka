use super::dna::{base, rc, K};
use super::fastq::{mate_headers, FastqSeqReader};
use super::index::build_index;
use super::input::read_open;
use super::types::{Reads, SeedCounts, SOLID};
use std::collections::HashMap;
use std::io;

type LoadedPairs = (Vec<Vec<u8>>, usize);
mod pairs;
mod residual;
mod seed_counts;
mod validate;
#[cfg(test)]
pub(super) use seed_counts::count_sampled_seed_kmers;
impl Reads {
    #[cfg(test)]
    pub(crate) fn load(fq1: &str, fq2: &str, max_pairs: Option<usize>) -> io::Result<Self> {
        Self::load_for_assembly(fq1, fq2, max_pairs, true, true)
    }

    pub(crate) fn load_for_assembly(
        fq1: &str,
        fq2: &str,
        max_pairs: Option<usize>,
        audit: bool,
        whole_sample: bool,
    ) -> io::Result<Self> {
        let (seqs, pairs) = pairs::parse_pairs(fq1, fq2, max_pairs, audit)?;
        let seed_counts = seed_counts::collect(&seqs, audit, whole_sample);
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
            seed_counts.counts.len()
        );
        Ok(Self {
            seqs,
            index,
            seed_counts,
            max_read_len,
            overhang_cache: Default::default(),
            overlength_rejections: Default::default(),
        })
    }
}
