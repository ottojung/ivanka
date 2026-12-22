use super::place::Table;

/// Log-probability, under the fitted model, of the stretches of each contig
/// that no read pair it explains covers: a contig that the reads produce
/// at rate `n / length` leaves a gap of `g` bases with probability about
/// `exp(-g * n / length)`.
pub(super) fn gaps(all: &[Vec<u8>], table: &Table, set: &[usize], owner: &[Option<usize>]) -> f64 {
    let mut covered: Vec<Vec<bool>> = set.iter().map(|&c| vec![false; all[c].len()]).collect();
    let mut counts = vec![0usize; set.len()];
    for ((entries, _), slot) in table.iter().zip(owner) {
        let Some(slot) = *slot else { continue };
        counts[slot] += 1;
        for &(c, _, lo, hi) in entries.iter().filter(|e| e.0 == set[slot]) {
            covered[slot][lo..hi].iter_mut().for_each(|b| *b = true);
            let _ = c;
        }
    }
    let mut total = 0.0;
    for (slot, bases) in covered.iter().enumerate() {
        let gap = bases.iter().filter(|b| !**b).count() as f64;
        total -= gap * counts[slot] as f64 / bases.len().max(1) as f64;
    }
    total
}

/// Development aid: with IVANKA_MODEL_DEBUG set, print every one- and
/// two-contig set's score.
pub(super) fn debug(all: &[Vec<u8>], table: &super::place::Table, pairs: usize) {
    if std::env::var("IVANKA_MODEL_DEBUG").is_err() {
        return;
    }
    for c in 0..all.len() {
        let lps: Vec<f64> = table
            .iter()
            .filter_map(|(e, n)| e.iter().find(|x| x.0 == c).map(|x| x.1 - n))
            .collect();
        let mean = lps.iter().sum::<f64>() / lps.len().max(1) as f64;
        eprintln!(
            "DBG contig {c} len={} placed={} mean_gain={mean:.1}",
            all[c].len(),
            lps.len()
        );
    }
    for a in 0..all.len() {
        for b in a..all.len() {
            let set: Vec<usize> = if a == b { vec![a] } else { vec![a, b] };
            let (ll, _, w) = super::em::fit(table, &set);
            let lens: Vec<usize> = set.iter().map(|&i| all[i].len()).collect();
            let value = super::select::score(all, table, &set, pairs);
            eprintln!("DBG {set:?} lens={lens:?} score={value:.1} ll={ll:.1} w={w:.3?}");
        }
    }
}
