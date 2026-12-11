use super::{circle, island, mapped_pairs, tiling, Entry, Reads, K};
mod lineage;
pub(super) use lineage::retain as retain_siblings;
mod primary;
pub(super) use primary::select;
mod secondary;
pub(super) use secondary::repair_secondary;
mod spike;
pub(super) use spike::split_phase;
use std::fs::File;
use std::io::{self, BufWriter, Write};

/// One complete FASTA replacement; no partially ranked output is exposed.
pub(super) fn write(path: &str, entries: &[Entry]) -> io::Result<()> {
    let mut output = BufWriter::new(File::create(path)?);
    for (header, sequence) in entries {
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
