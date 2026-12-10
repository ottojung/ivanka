//! Emit the mask-chosen pair, then optionally append H4 candidates.
#[cfg(feature = "rescue-pair-replacement")]
use super::extend::extend;

pub(in super::super) fn emit(
    output: &mut Vec<(String, Vec<u8>)>,
    seqs: &[Vec<u8>],
    pairs: &[usize],
    a: usize,
    b: usize,
    max: usize,
) {
    let parent = output[0].clone();
    let entry = |i: usize| {
        if i == 0 {
            parent.clone()
        } else {
            (
                format!(">ivanka_reservoir_{} len={}", i, seqs[i].len()),
                seqs[i].clone(),
            )
        }
    };
    *output = vec![entry(a), entry(b)];
    eprintln!("IVANKA_RESERVOIR_PAIR components={a},{b}");
    #[cfg(feature = "rescue-pair-replacement")]
    extend(output, seqs, pairs, a, b, max);
    #[cfg(not(feature = "rescue-pair-replacement"))]
    let _ = (pairs, max);
}
