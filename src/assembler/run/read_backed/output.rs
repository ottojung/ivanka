use super::{circle, ranking, scoring::Statistics, tiling, Entry, Reads};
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

// A component with a read-unsubstantiated internal join contributes both
// flanks instead of one bridge. Every rendered piece is a subsequence of the
// native contig; no base is invented, reordered or reoriented across the gap.
pub(super) fn component(
    contigs: &[Vec<u8>],
    reads: &Reads,
    statistics: &Statistics,
    chosen: usize,
) -> Vec<Entry> {
    let joined = ranking::junction(&statistics.depth[chosen], &statistics.spans[chosen]);
    let native = &contigs[chosen];
    let repaired = if joined.is_some() {
        None
    } else {
        circle::repair(native, &statistics.depth[chosen], reads)
    };
    let (sequence, depth): (&[u8], &[u32]) = match &repaired {
        Some((seq, depths)) => (seq, depths),
        None => (native, &statistics.depth[chosen]),
    };
    let header = format!(">ivanka_{}", chosen + 1);
    if repaired.is_some() {
        eprintln!("IVANKA_READ_BACKED_REOPENED_CYCLE len={}", sequence.len());
    }
    let trim = circle::terminal_prefix_trim(sequence, reads);
    if trim > 0 {
        eprintln!(
            "IVANKA_READ_BACKED_TERMINAL_REDUNDANCY len={} trim={}",
            sequence.len(),
            trim
        );
    }
    // The emitted len= must describe bases actually rendered, so shift the
    // junction intervals by any read-unsupported terminal prefix trim before
    // naming the piece. Island clipping and tiling remain the base rule.
    let (sequence, depth): (&[u8], &[u32]) = if trim > 0 && trim < sequence.len() {
        let depth_end = sequence.len().saturating_sub(super::K - 1);
        (
            &sequence[trim..],
            &depth[trim.min(depth.len())..depth_end.min(depth.len())],
        )
    } else {
        (sequence, depth)
    };
    ranking::pieces(joined, sequence.len() + trim)
        .into_iter()
        .enumerate()
        .filter_map(|(index, (from, to))| {
            let from = from.saturating_sub(trim);
            let to = to.saturating_sub(trim).min(sequence.len());
            (from < to).then_some((index, (from, to)))
        })
        .flat_map(|(index, (from, to))| {
            let name = format!("{header} len={}", to - from);
            let name = if index == 0 {
                name
            } else {
                format!("{name}_flank{}", index + 1)
            };
            tiling::present(sequence, depth, (from, to), &name)
        })
        .collect()
}
