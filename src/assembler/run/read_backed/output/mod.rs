use super::{circle, island, rc, tiling, Entry, Reads, K};
#[cfg(feature = "final-containment-experiment")]
mod containment;
mod phase_variants;
pub(super) use phase_variants::{append, append_late};
mod primary;
pub(super) use primary::select;
mod repeat_join;
pub(super) use repeat_join::trim_repeat;
mod secondary;
pub(super) use secondary::repair_secondary;
use std::fs::File;
use std::io::{self, BufWriter, Write};

/// One complete FASTA replacement; no partially ranked output is exposed.
pub(super) fn write(path: &str, entries: &[Entry]) -> io::Result<()> {
    #[cfg(feature = "final-containment-experiment")]
    let entries = &containment::prune(entries);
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
