//! Reference-blind fallback for candidates sharing much of their pair evidence.
//! Select existing paths only; no new joins, bases, or inference of long-range
//! phase. The pair counts are an evidence criterion, not a proof of abundance.
use super::{Entry, Statistics, K};
mod emit;
mod fit;
mod relative;
mod search;

pub(in super::super) fn replace(
    output: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    stats: &Statistics,
    eligible: &[bool],
    primary: usize,
    masks: &[u16],
    allow_strict: bool,
) {
    if eligible.iter().filter(|&&e| e).count() < 2 {
        return;
    }
    let length = |i: usize| {
        if i == primary {
            output[0].1.len()
        } else {
            contigs[i].len()
        }
    };
    let lengths: Vec<_> = (0..contigs.len()).map(length).collect();
    let qualified: Vec<_> = eligible
        .iter()
        .enumerate()
        .map(|(i, &e)| {
            e && lengths[i] >= 500 && stats.coverage[i] * 100 >= (contigs[i].len() - K + 1) * 95
        })
        .collect();
    let strict = (allow_strict && eligible.iter().filter(|&&e| e).count() >= 3)
        .then(|| search::best(masks, &qualified, &lengths, primary))
        .flatten();
    let Some((a, b)) = strict.or_else(|| relative::best(masks, &qualified, &lengths, primary))
    else {
        return;
    };
    if strict.is_some() {
        eprintln!("IVANKA_PAIR_COVER primary={primary} components={a},{b}");
    } else {
        eprintln!("IVANKA_CONDITIONAL_PAIR_COVER primary={primary} components={a},{b}");
    }
    emit::pair(output, contigs, primary, a, b);
}
