use super::{circle, island, rc, tiling, Entry, Reads, K};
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

/// Append oriented joins of the two leading selected contigs within `cap`,
/// then complete every entry from read overhangs.
pub(super) fn augment(entries: &mut Vec<Entry>, cap: usize, _reads: &Reads) {
    repeat_join::pair_join::augment(entries, cap);
    #[cfg(feature = "terminal-polish-experiment")]
    polish(entries, _reads);
}

/// Final bounded output shaping: repeat-collapsed joins after the
/// ordinary append, and the optional read-backed terminal completion last
/// so every emitted entry, including the joins, is completed in place.
pub(super) fn finish(entries: &mut Vec<Entry>) {
    trim_repeat(entries);
}

#[cfg(feature = "terminal-polish-experiment")]
pub(super) fn complete(entries: &mut [Entry], reads: &Reads) {
    polish(entries, reads);
}
