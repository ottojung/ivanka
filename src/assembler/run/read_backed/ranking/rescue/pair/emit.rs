//! Emit the mask-chosen pair.
pub(in super::super) fn emit(
    output: &mut Vec<(String, Vec<u8>)>,
    seqs: &[Vec<u8>],
    a: usize,
    b: usize,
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
}
