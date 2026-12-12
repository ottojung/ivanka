use super::{circle, island, rc, tiling, Entry, Reads, K};
#[cfg(feature = "final-union-consolidation-experiment")]
use super::{fasta_seeds, rolling_canonical_kmers};
mod phase_variants;
pub(super) use phase_variants::{append, append_late};
mod primary;
pub(super) use primary::select;
mod repeat_join;
pub(super) use repeat_join::trim_repeat;
#[cfg(feature = "final-union-consolidation-experiment")]
mod consolidate;
mod secondary;
pub(super) use secondary::repair_secondary;
use std::fs::File;
use std::io::{self, BufWriter, Write};

/// One complete FASTA replacement; no partially ranked output is exposed.
/// The optional consolidation runs here, after every selection stage, so
/// its covering union is exactly the emitted union.
pub(super) fn write(path: &str, entries: &mut Vec<Entry>, _seeds: Option<&str>) -> io::Result<()> {
    #[cfg(feature = "final-union-consolidation-experiment")]
    consolidate::consolidate(entries, _seeds)?;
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
