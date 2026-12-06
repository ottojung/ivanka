use super::trimming;
use super::{circle, island, tiling, Entry, Reads, K};
mod primary;
pub(super) use primary::select;
mod secondary;
pub(super) use secondary::repair_secondary;
// Read-derived terminal-redundancy trim for every secondary emit path.
// Returns the trimmed suffix; genuine supported junctions yield zero trim.
pub(super) fn trimmed_slice<'a>(sequence: &'a [u8], reads: &Reads) -> &'a [u8] {
    let trim = circle::terminal_prefix_trim(sequence, reads);
    if trim > 0 && trim < sequence.len() {
        eprintln!(
            "IVANKA_TERMINAL_PREFIX_TRIM original={} trimmed={}",
            sequence.len(),
            sequence.len() - trim
        );
        &sequence[trim..]
    } else {
        sequence
    }
}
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
