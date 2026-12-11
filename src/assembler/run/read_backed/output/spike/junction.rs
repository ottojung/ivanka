use super::coverage;
use super::Reads;

const WINDOW: usize = 200;
const EDGE: usize = 500;
const MIN_RATE_PCT: u32 = 4;
const RATIO: u32 = 25;
const STEP_NUM: u32 = 3;
const STEP_DEN: u32 = 2;

/// A composite of two read populations shows a sharp mismatch spike where
/// they meet, beside a coverage step. Pure contigs keep a flat rate.
pub(super) fn find(seq: &[u8], reads: &Reads) -> Option<usize> {
    if seq.len() < 2 * (EDGE + WINDOW) {
        return None;
    }
    let (coverage, mismatch) = coverage::tally(seq, reads);
    let stat = |w: usize| {
        let s = w * WINDOW;
        let cov: u32 = coverage[s..s + WINDOW].iter().sum();
        let poor: u32 = mismatch[s..s + WINDOW].iter().sum();
        (cov, poor * 1000 / cov.max(1))
    };
    let windows = seq.len() / WINDOW;
    let mut rates: Vec<u32> = (0..windows).map(|w| stat(w).1).collect();
    rates.sort_unstable();
    let median = rates[windows / 2].max(1);
    let mean = |from: usize, to: usize| -> u32 {
        coverage[from..to].iter().sum::<u32>() / (to - from) as u32
    };
    let mut best: Option<(u32, usize)> = None;
    for w in (EDGE / WINDOW)..(windows - EDGE / WINDOW) {
        let (cov, rate) = stat(w);
        if cov == 0 || rate < MIN_RATE_PCT * 10 || rate < median * RATIO {
            continue;
        }
        let left = mean((w - 2) * WINDOW, (w - 1) * WINDOW);
        let right = mean((w + 1) * WINDOW, (w + 2) * WINDOW);
        let (lo, hi) = (left.min(right), left.max(right));
        if hi * STEP_DEN < lo * STEP_NUM || hi < 30 {
            continue;
        }
        let score = rate * (hi - lo);
        if best.is_none_or(|(best_score, _)| score > best_score) {
            best = Some((score, w * WINDOW + WINDOW / 2));
        }
    }
    best.map(|(_, position)| position)
}
