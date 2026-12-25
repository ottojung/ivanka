mod gate;
use super::{rc, K};

/// Append independently supported novel paths after ordinary shaping, unless
/// the selection already holds two distinct full-length haplotypes.
pub(super) fn append_novel(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<Vec<u8>>,
    cap: usize,
) {
    if gate::two_haplotypes(contigs, &variants) {
        eprintln!("IVANKA_NOVEL_APPEND skipped={}", variants.len());
        return;
    }
    for seq in variants {
        if contigs.len() >= cap {
            break;
        }
        eprintln!("IVANKA_NOVEL_APPEND len={}", seq.len());
        contigs.push((format!(">ivanka_novel len={}", seq.len()), seq));
    }
}
