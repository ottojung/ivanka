use super::{circle, island, rc, tiling, Entry, KmerCounts, Reads, K};
mod phase_variants;
pub(super) use phase_variants::{append, append_late};
mod orient;
mod primary;
pub(super) use primary::select;
#[cfg(feature = "terminal-polish-experiment")]
mod polish;
#[cfg(feature = "terminal-polish-experiment")]
pub(super) use polish::polish;
mod repeat_join;
pub(super) use repeat_join::trim_repeat;
mod secondary;
pub(super) use secondary::repair_secondary;
use std::fs::File;
use std::io::{self, BufWriter, Write};

/// One complete FASTA replacement; no partially ranked output is exposed.
pub(super) fn write(path: &str, entries: &[Entry]) -> io::Result<()> {
    let mut output = BufWriter::new(File::create(path)?);
    for (header, sequence) in &orient::co_orient(entries) {
        output.write_all(header.as_bytes())?;
        output.write_all(b"\n")?;
        output.write_all(sequence)?;
        output.write_all(b"\n")?;
    }
    output.flush()
}

pub(super) fn report(count: usize, chosen: usize, statistics: &super::scoring::Statistics) {
    eprintln!(
        "IVANKA_READ_BACKED_SELECTION native {} selected [{}] covered_31mers [{}] supporting_pairs [{}] read_support_products [{}]",
        count, chosen, statistics.coverage[chosen], statistics.pairs[chosen],
        statistics.coverage[chosen] * statistics.pairs[chosen]
    );
}

/// Append read-supported novel paths within `cap`, then join collinear
/// overlapping pieces of one haplotype within the same cap.
pub(super) fn augment(entries: &mut Vec<Entry>, cap: usize, novel: Vec<(Vec<u8>, bool)>) {
    phase_variants::append_novel(entries, novel, cap);
    repeat_join::join_collinear(entries, cap);
}

/// Final bounded output shaping: repeat-collapsed joins first, then the
/// optional read-backed terminal polish of the dominant contig.
pub(super) fn finish(entries: &mut Vec<Entry>, reads: &Reads) {
    trim_repeat(entries);
    #[cfg(feature = "terminal-polish-experiment")]
    polish(entries, reads);
    #[cfg(feature = "post-polish-fusion-split-experiment")]
    super::ranking::split_fusion_final(entries, reads);
}
