//! Feature-gated replacement of fused contigs by their two flanks.
//! Every entry is checked once, in order; a split entry is not re-checked.
use super::detect::{junction, repeated};
use super::profile::spans;
use super::{Entry, Reads};

fn one(header: String, sequence: Vec<u8>, reads: &Reads, output: &mut Vec<Entry>) {
    let Some(point) = junction(&spans(&sequence, reads), sequence.len()) else {
        output.push((header, sequence));
        return;
    };
    let (left, right) = sequence.split_at(point);
    if repeated(left, right) {
        eprintln!("IVANKA_FUSION_REPEAT at={point}");
        output.push((header, sequence));
        return;
    }
    eprintln!(
        "IVANKA_FUSION_SPLIT at={point} left={} right={}",
        left.len(),
        right.len()
    );
    output.push((format!(">ivanka_split_1 len={}", left.len()), left.to_vec()));
    output.push((
        format!(">ivanka_split_2 len={}", right.len()),
        right.to_vec(),
    ));
}

pub(in super::super::super) fn emit(output: &mut Vec<Entry>, reads: &Reads) {
    let entries = std::mem::take(output);
    for (header, sequence) in entries {
        one(header, sequence, reads, output);
    }
}
