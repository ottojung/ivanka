use super::place::Table;

/// EM rounds fitting the contig weights.
const ROUNDS: usize = 30;

pub(super) fn log_add(a: f64, b: f64) -> f64 {
    let (hi, lo) = if a > b { (a, b) } else { (b, a) };
    if lo == f64::NEG_INFINITY {
        hi
    } else {
        hi + (lo - hi).exp().ln_1p()
    }
}

/// Log-likelihood of the sample under the contigs in `set` (indices into
/// the table's contigs) plus a noise component, with fitted weights, and
/// for each pair the slot in `set` that most likely produced it.
pub(super) fn fit(table: &Table, set: &[usize]) -> (f64, Vec<Option<usize>>, Vec<f64>) {
    let k = set.len() + 1;
    let mut w = vec![1.0 / k as f64; k];
    let mut total = 0.0;
    let mut owner = vec![None; table.len()];
    for _ in 0..ROUNDS {
        let mut next = vec![0.0; k];
        total = 0.0;
        for (p, (entries, noise)) in table.iter().enumerate() {
            let mut terms = vec![w[k - 1].ln() + noise];
            let mut slots = vec![k - 1];
            for &(c, lp, _, _) in entries {
                if let Some(slot) = set.iter().position(|&s| s == c) {
                    terms.push(w[slot].ln() + lp);
                    slots.push(slot);
                }
            }
            let sum = terms.iter().fold(f64::NEG_INFINITY, |a, &t| log_add(a, t));
            total += sum;
            owner[p] = None;
            for (t, s) in terms.iter().zip(slots) {
                next[s] += (t - sum).exp();
                if s < k - 1 && t - sum > 0.5f64.ln() {
                    owner[p] = Some(s);
                }
            }
        }
        let n: f64 = next.iter().sum();
        w = next.iter().map(|x| (x / n).max(1e-12)).collect();
    }
    (total, owner, w)
}
