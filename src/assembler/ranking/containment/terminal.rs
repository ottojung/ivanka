use super::identity::near_identical;

pub(super) fn terminal_match(seq: &[u8], reverse: &[u8], prior: &[u8]) -> bool {
    let n = prior.len();
    [
        &seq[..n],
        &seq[seq.len() - n..],
        &reverse[..n],
        &reverse[reverse.len() - n..],
    ]
    .iter()
    .any(|window| near_identical(window, prior))
}
