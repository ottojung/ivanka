//! Feature-gated replacement of a fused primary by its two flanks.
use super::detect::{junction, repeated};
use super::profile::spans;
use super::{Entry, Reads};

pub(in super::super::super) fn emit(output: &mut Vec<Entry>, reads: &Reads) {
    let Some((_, sequence)) = output.first() else {
        return;
    };
    let Some(point) = junction(&spans(sequence, reads), sequence.len()) else {
        return;
    };
    let (left, right) = sequence.split_at(point);
    if repeated(left, right) {
        eprintln!("IVANKA_FUSION_REPEAT at={point}");
        return;
    }
    eprintln!(
        "IVANKA_FUSION_SPLIT at={point} left={} right={}",
        left.len(),
        right.len()
    );
    *output = vec![
        (format!(">ivanka_split_1 len={}", left.len()), left.to_vec()),
        (
            format!(">ivanka_split_2 len={}", right.len()),
            right.to_vec(),
        ),
    ];
}
