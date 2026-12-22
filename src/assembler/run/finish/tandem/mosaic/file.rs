use super::{read, recombine, write};

/// File-level entry: read Ivanka's own FASTA, append any crossover products,
/// and rewrite it only when something was added.
pub(crate) fn exchange(path: &str, written: usize, max: usize) -> std::io::Result<usize> {
    let records = read(path)?;
    let (records, added) = recombine(records, max);
    if added == 0 {
        return Ok(written);
    }
    write(path, &records)
}
