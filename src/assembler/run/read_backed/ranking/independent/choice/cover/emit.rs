use super::Entry;
pub(super) fn pair(
    output: &mut Vec<Entry>,
    contigs: &[Vec<u8>],
    primary: usize,
    a: usize,
    b: usize,
) {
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
