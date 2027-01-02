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
    let (mut total, mut owner) = (0.0, vec![None; table.len()]);
    let mut slot_of = vec![usize::MAX; set.iter().max().map_or(0, |m| m + 1)];
    for (slot, &c) in set.iter().enumerate().rev() {
        slot_of[c] = slot;
    }
    let (mut terms, mut slots) = (Vec::new(), Vec::new());
    for _ in 0..ROUNDS {
        let mut next = vec![0.0; k];
        total = 0.0;
        let logw: Vec<f64> = w.iter().map(|x| x.ln()).collect();
        for (p, (entries, noise)) in table.iter().enumerate() {
            terms.clear();
            slots.clear();
            terms.push(logw[k - 1] + noise);
            slots.push(k - 1);
            for &(c, lp, _, _) in entries {
                let slot = slot_of.get(c).copied().unwrap_or(usize::MAX);
                if slot != usize::MAX {
                    terms.push(logw[slot] + lp);
                    slots.push(slot);
                }
            }
            let sum = terms.iter().fold(f64::NEG_INFINITY, |a, &t| log_add(a, t));
            total += sum;
            owner[p] = None;
            for (t, &s) in terms.iter().zip(&slots) {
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
