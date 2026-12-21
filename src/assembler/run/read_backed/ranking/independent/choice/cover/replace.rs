use super::search;
use super::{Entry, Statistics, K};

pub(in super::super::super) fn replace(
    output: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    stats: &Statistics,
    eligible: &[bool],
    primary: usize,
    masks: &[u16],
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
            (
                format!(">ivanka_{} len={}", i + 1, contigs[i].len()),
                contigs[i].clone(),
            )
        }
    };
    *output = vec![entry(a), entry(b)];
}
