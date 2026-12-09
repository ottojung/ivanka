use super::{Entry, Reservoir};

pub(super) fn exact(
    primary: &Entry,
    seqs: &[Vec<u8>],
    a: usize,
    b: usize,
    pure: bool,
) -> Reservoir {
    let entry = |i: usize| {
        if i == 0 {
            primary.clone()
        } else {
            (
                format!(">ivanka_reservoir_{} len={}", i, seqs[i].len()),
                seqs[i].clone(),
            )
        }
    };
    Reservoir {
        entries: vec![entry(a), entry(b)],
        pure,
    }
}
