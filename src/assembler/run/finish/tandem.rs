//! A path can run from the end of one genome into the start of a second,
//! homologous genome through their shared terminal repeat, or wrap past its
//! own end into its own start. Such a contig holds two homologous copies in
//! tandem. It is split into the two copies, and a piece that only repeats
//! another written contig is dropped. Reference-blind: only Ivanka's own
//! output is consulted.
mod band;
mod detect;
mod fasta;
#[cfg(any(
    feature = "closed-cycle-linearization-experiment",
    feature = "mosaic-exchange-experiment"
))]
pub(super) use fasta::{read, write};
#[cfg(feature = "mosaic-exchange-experiment")]
mod mosaic;
mod retain;
#[cfg(all(test, feature = "tandem-homolog-split-experiment"))]
mod tests;
use super::{rolling_canonical_kmers, FastMap};

/// Rewrite the FASTA at `path`; return the number of contigs it now holds.
pub(super) fn split(path: &str, written: usize, max: usize) -> std::io::Result<usize> {
    let written = if cfg!(feature = "tandem-homolog-split-experiment") {
        split_tandem(path, written)?
    } else {
        written
    };
    #[cfg(feature = "mosaic-exchange-experiment")]
    let written = mosaic::exchange(path, written, max)?;
    Ok(written)
}

fn split_tandem(path: &str, written: usize) -> std::io::Result<usize> {
    let records = fasta::read(path)?;
    let mut out: Vec<(String, Vec<u8>, bool)> = Vec::new();
    for (id, seq) in records {
        let Some(t) = detect::find(&seq) else {
            out.push((id, seq, false));
            continue;
        };
        eprintln!(
            "IVANKA_TANDEM_SPLIT {id} len={} first_end={} second_start={}",
            seq.len(),
            t.first_end,
            t.second_start
        );
        out.push((id.clone(), seq[..t.first_end].to_vec(), true));
        out.push((id + "_tandem", seq[t.second_start..].to_vec(), true));
    }
    if out.iter().all(|record| !record.2) {
        return Ok(written);
    }
    retain::keep(out, path)
}
