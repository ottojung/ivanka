//! Apply the anchored witness to every emitted contig.
use super::{trim_length, Reads};

/// Drop a read-rejected leading copy and keep the header length truthful.
pub(crate) fn terminal_trim(entries: &mut [(String, Vec<u8>)], reads: &Reads) {
    for (header, sequence) in entries.iter_mut() {
        let cut = trim_length(sequence, reads);
        if cut == 0 || cut >= sequence.len() {
            continue;
        }
        eprintln!(
            "IVANKA_TERMINAL_EXTENSION_TRIM original={} trimmed={}",
            sequence.len(),
            sequence.len() - cut
        );
        sequence.drain(..cut);
        if let Some((name, _)) = header.rsplit_once(" len=") {
            *header = format!("{name} len={}", sequence.len());
        }
    }
}
