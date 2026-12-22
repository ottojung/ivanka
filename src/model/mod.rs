//! One penalized read likelihood that scores a set of contigs; see
//! docs/model-core.md. Built only with the `model-report` feature, which
//! reports the score and changes no output.
mod anchor;
mod cost;
mod em;
mod gaps;
mod indel;
mod io;
mod place;
mod select;
#[cfg(test)]
mod tests;

pub(crate) use io::after_write;
pub(crate) use select::choose;

/// Report the score of the emitted set and of the set the model would pick
/// from `emitted` plus `pool`; with IVANKA_MODEL_FASTA set, write that set.
pub(crate) fn report(label: &str, emitted: &[Vec<u8>], pool: &[Vec<u8>], seqs: &[Vec<u8>]) {
    let mut all: Vec<Vec<u8>> = emitted.to_vec();
    for seq in pool {
        if !all.contains(seq) {
            all.push(seq.clone());
        }
    }
    let pairs = io::pairs(seqs);
    let table = place::table(&all, &pairs);
    let emitted_set: Vec<usize> = (0..emitted.len()).collect();
    let base = select::score(&all, &table, &emitted_set, pairs.len());
    let (chosen, best) = choose(&all, &table, pairs.len());
    gaps::debug(&all, &table, pairs.len());
    eprintln!(
        "IVANKA_MODEL {label} pairs={} candidates={} emitted={} score={base:.1} chosen={:?} chosen_score={best:.1}",
        pairs.len(), all.len(), emitted.len(), chosen
    );
    if let Ok(path) = std::env::var("IVANKA_MODEL_FASTA") {
        let text: String = chosen
            .iter()
            .map(|&i| {
                format!(
                    ">model_{i} len={}\n{}\n",
                    all[i].len(),
                    String::from_utf8_lossy(&all[i])
                )
            })
            .collect();
        let _ = std::fs::write(path, text);
    }
}
