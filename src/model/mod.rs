//! One penalized read likelihood that scores a set of contigs; see
//! docs/model-core.md (step 2). Off unless `--model-report` is given: then,
//! after the output is written, one `IVANKA_MODEL_REPORT {json}` line on
//! standard error gives the score of the emitted set and of the set the
//! model's greedy search would pick. The output never changes.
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
use std::sync::atomic::{AtomicBool, Ordering};

static ENABLED: AtomicBool = AtomicBool::new(false);

/// Turn the report on for this process (the `--model-report` option).
pub(crate) fn enable() {
    ENABLED.store(true, Ordering::Relaxed);
}

pub(crate) fn enabled() -> bool {
    ENABLED.load(Ordering::Relaxed)
}

/// Score the emitted set and the set the model picks from `emitted` plus
/// `pool`, and print the report line.
fn report(label: &str, emitted: &[Vec<u8>], pool: &[Vec<u8>], seqs: &[Vec<u8>]) {
    let start = std::time::Instant::now();
    let mut all: Vec<Vec<u8>> = emitted.to_vec();
    for seq in pool {
        if !all.contains(seq) {
            all.push(seq.clone());
        }
    }
    select::unwrap(&mut all);
    let pairs = io::pairs(seqs);
    let table = place::table(&all, &pairs);
    let emitted_set: Vec<usize> = (0..emitted.len()).collect();
    let base = select::score(&all, &table, &emitted_set, pairs.len());
    let (chosen, best) = select::choose(&all, &table, pairs.len());
    let line = io::Line {
        path: label,
        pairs: pairs.len(),
        candidates: all.len(),
        emitted: emitted.len(),
        emitted_score: base,
        chosen: &chosen,
        chosen_score: best,
        ms: start.elapsed().as_millis(),
    };
    eprintln!("IVANKA_MODEL_REPORT {}", line.json());
}
