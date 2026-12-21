mod gate;
mod novel;
pub(super) use super::{rc, K};

/// Append high-support alternative paths before cap-based selection.
pub(crate) fn append(contigs: &mut Vec<(String, Vec<u8>)>, variants: Vec<Vec<u8>>) {
    let mut seen = contigs
        .iter()
        .flat_map(|(_, seq)| [seq.clone(), rc(seq)])
        .collect::<std::collections::HashSet<_>>();
    let mut added = 0usize;
    for seq in variants {
        let rev = rc(&seq);
        if seen.insert(seq.clone()) {
            seen.insert(rev);
            contigs.push((format!(">ivanka_native_variant_{added}"), seq));
            added += 1;
        }
    }
    if added != 0 {
        eprintln!("IVANKA_PHASE_VARIANTS_ADDED {added}");
    }
}

/// Add phase-variant paths from the post-prune graph when `cap` remains.
pub(crate) fn append_late(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<(Vec<u8>, usize)>,
    cap: usize,
) {
    let mut added = 0usize;
    for (seq, _) in variants {
        if contigs.len() >= cap || contigs.iter().any(|(_, c)| c == &seq || rc(c) == seq) {
            continue;
        }
        contigs.push((format!(">ivanka_native_late_phase_variant_{added}"), seq));
        added += 1;
    }
    if added != 0 {
        eprintln!("IVANKA_LATE_PHASE_VARIANTS_ADDED {added}");
    }
}

pub(crate) use novel::append_novel;
