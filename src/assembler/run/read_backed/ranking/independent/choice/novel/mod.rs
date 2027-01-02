//! Collect sequence-novel, read-supported paths that a shared backbone hides
//! from the exclusive-primary abundance estimate.
use super::Entry;

mod candidates;
use super::admit::admit;
#[cfg(test)]
pub(super) use super::admit::near_copy;
use candidates::ranked;

/// Minimum original pairs that place on a path and not on the primary.
const MIN_SUPPORT: usize = 100;
/// Maximum number of collected novel paths.
const MAX_NOVEL: usize = 5;

/// Novel paths join the output only when the append experiment is built in.
///
/// The boolean is true for a path that is a near-copy of an emitted contig but
/// is attested by its own original-pair component. The ordinary near-copy
/// policy is a sequence-similarity proxy for "already represented"; a
/// component that no emitted path covers is direct evidence of the opposite,
/// so the caller may append such a path even when its k-mers are shared.
/// With `component-near-copy-experiment` off every boolean is false and the
/// behaviour is the ordinary one.
pub(crate) fn collect(
    emitted: &[Entry],
    contigs: &[Vec<u8>],
    eligible: &[bool],
    primary: usize,
    masks: &[u16],
) -> Vec<(Vec<u8>, bool)> {
    if !cfg!(feature = "novel-path-append-experiment") {
        return Vec::new();
    }
    let placed = masks.iter().filter(|&&mask| mask != 0).count();
    let mut kept: Vec<(Vec<u8>, bool)> = Vec::new();
    for (support, i) in ranked(contigs, eligible, primary, masks) {
        if kept.len() == MAX_NOVEL {
            break;
        }
        if let Some(path) = admit(emitted, &kept, contigs, i, support, placed, MIN_SUPPORT) {
            eprintln!(
                "IVANKA_NOVEL_PATH component={i} len={} support={support}{}",
                path.0.len(),
                if path.1 { " attested" } else { "" }
            );
            kept.push(path);
        }
    }
    kept
}

#[cfg(all(test, feature = "novel-path-append-experiment"))]
mod tests;
