//! Rank attested candidates by descending single-parent attribution.

use super::attribution::attribution;

pub(super) struct Candidate {
    pub index: usize,
    pub best: f64,
    pub union: f64,
}

pub(super) fn ranked(variants: &[(Vec<u8>, bool)], base: &[(String, Vec<u8>)]) -> Vec<Candidate> {
    let mut ranked: Vec<Candidate> = variants
        .iter()
        .enumerate()
        .filter(|(_, (_, attested))| *attested)
        .map(|(index, (seq, _))| {
            let (best, union) = attribution(seq, base);
            Candidate { index, best, union }
        })
        .collect();
    ranked.retain(|candidate| {
        let keep = candidate.best >= 0.5;
        if !keep {
            eprintln!(
                "IVANKA_NOVEL_APPEND floor_reject len={} best={:.4} union={:.4}",
                variants[candidate.index].0.len(),
                candidate.best,
                candidate.union
            );
        }
        keep
    });
    ranked.sort_by(|a, b| {
        b.best
            .total_cmp(&a.best)
            .then((a.union - a.best).total_cmp(&(b.union - b.best)))
            .then(a.index.cmp(&b.index))
    });
    ranked
}
