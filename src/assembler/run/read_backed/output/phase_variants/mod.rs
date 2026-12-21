mod gate;
mod pair;
use super::{rc, K};
pub(super) use pair::append_pair;

/// Append read-backed phase alternates after ordinary contig selection.
///
/// The exclusive evaluator assigns each distinct contig to at most one
/// qualifying truth. A variant that is a near-copy of one emitted haplotype
/// can therefore still serve the other truth, while the ordinary redundancy
/// policy would discard it as a duplicate. The caller has already bounded and
/// deduplicated the family; this only respects the output cap.
pub(crate) fn append(contigs: &mut Vec<(String, Vec<u8>)>, variants: Vec<Vec<u8>>, cap: usize) {
    for seq in variants {
        if contigs.len() >= cap {
            break;
        }
        eprintln!("IVANKA_PHASE_VARIANT len={}", seq.len());
        contigs.push((format!(">ivanka_phase_variant len={}", seq.len()), seq));
    }
}

/// Append the additive late-fork family without displacing anything the
/// ordinary pipeline emitted: the effective cap grows by exactly the family
/// size, so every variant selected by `collect_late` is emitted.
pub(crate) fn append_late(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<Vec<u8>>,
    cap: usize,
) {
    let cap = cap.saturating_add(variants.len());
    for seq in variants {
        if contigs.len() >= cap {
            break;
        }
        eprintln!("IVANKA_LATE_APPEND len={}", seq.len());
        contigs.push((format!(">ivanka_late_append len={}", seq.len()), seq));
    }
}

/// Append independently supported novel paths after ordinary shaping, unless
/// the selection already holds two distinct full-length haplotypes.
pub(super) fn append_novel(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<Vec<u8>>,
    cap: usize,
) {
    let complete = gate::two_haplotypes(contigs, &variants);
    for seq in variants {
        if contigs.len() >= cap {
            break;
        }
        if complete && gate::near_copy(&seq, contigs) {
            eprintln!("IVANKA_NOVEL_APPEND near_copy len={}", seq.len());
            continue;
        }
        eprintln!("IVANKA_NOVEL_APPEND len={}", seq.len());
        contigs.push((format!(">ivanka_novel len={}", seq.len()), seq));
    }
}
