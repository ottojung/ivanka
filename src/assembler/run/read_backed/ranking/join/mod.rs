//! Low-depth end joining. In a low-depth sample the lone primary often stops
//! where another of Ivanka's own candidates, grown from other seeds, goes
//! on: the two overlap near-identically at the primary's end (a 31-mer
//! anchor within its last 130 bases, then at least 95% identity over up to
//! 150 bases). The candidate's bases past that end are appended, the longest
//! such tail first, at each end for a few rounds. Only Ivanka's own contigs
//! are consulted; no base is inferred. Deeper samples are unchanged.
mod kmers;
mod overlap;
#[cfg(test)]
mod tests;
use super::{rc, Entry, Reads, K};

/// At most this many joins per end.
const ROUNDS: usize = 4;

pub(in super::super) fn extend(output: &mut [Entry], candidates: &[Vec<u8>], reads: &Reads) {
    if output.len() != 1 || !enabled(reads, output[0].1.len()) {
        return;
    }
    let forward: Vec<kmers::Kmers> = candidates.iter().map(|c| kmers::Kmers::new(c)).collect();
    let mut seq = output[0].1.clone();
    for _ in 0..2 {
        for _ in 0..ROUNDS {
            match overlap::best_gain(&seq, &forward) {
                Some(tail) if !kmers::repeats(&seq, &tail) => seq.extend_from_slice(&tail),
                _ => break,
            }
        }
        seq = rc(&seq);
    }
    if seq.len() != output[0].1.len() {
        eprintln!(
            "IVANKA_LD_JOIN old_len={} new_len={}",
            output[0].1.len(),
            seq.len()
        );
        let header = &output[0].0;
        let stem = header.split(" len=").next().unwrap_or(header).to_owned();
        output[0] = (format!("{stem} len={}", seq.len()), seq);
    }
}

/// Read bases per primary base below which a sample counts as low-depth
/// (30-fold samples measure about 30-60 here, 100-fold ones over 100).
const LOW_DEPTH: usize = 64;

/// Each original read is stored in both orientations.
fn enabled(reads: &Reads, primary: usize) -> bool {
    let bases: usize = reads.seqs.iter().map(Vec::len).sum::<usize>() / 2;
    bases < LOW_DEPTH * primary
}
