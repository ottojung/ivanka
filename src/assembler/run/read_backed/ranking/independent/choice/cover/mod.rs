//! Reference-blind fallback for candidates sharing much of their pair evidence.
//! Select existing paths only; no new joins, bases, or inference of long-range
//! phase. The pair counts are an evidence criterion, not a proof of abundance.
use super::{Entry, Statistics, K};
mod fit;
mod search;

pub(in super::super) fn replace(
    output: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    stats: &Statistics,
    eligible: &[bool],
    primary: usize,
    masks: &[u16],
    reads: &super::super::Reads,
) {
    // Only try this when the original conservative exclusive-primary check
    // failed and at least three candidates survived read-breadth filtering.
    if eligible.iter().filter(|&&e| e).count() < 3 {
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
    let Some((a, b)) = search::best(masks, &qualified, &lengths, primary) else {
        return;
    };
    eprintln!("IVANKA_PAIR_COVER primary={primary} components={a},{b}");
    let entry = |i: usize| {
        if i == primary {
            output[0].clone()
        } else {
            let t = super::super::super::super::output::trimmed_slice(&contigs[i], reads);
            (format!(">ivanka_{} len={}", i + 1, t.len()), t.to_vec())
        }
    };
    *output = vec![entry(a), entry(b)];
}
