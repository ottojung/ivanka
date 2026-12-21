use super::{gate, rc};

/// Append independently supported novel paths after ordinary shaping, unless
/// the selection already holds two distinct full-length haplotypes.
pub(crate) fn append_novel(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<Vec<u8>>,
    cap: usize,
) {
    if gate::two_haplotypes(contigs, &variants) {
        eprintln!("IVANKA_NOVEL_APPEND skipped={}", variants.len());
        return;
    }
    let mut seen = contigs
        .iter()
        .flat_map(|(_, seq)| [seq.clone(), rc(seq)])
        .collect::<std::collections::HashSet<_>>();
    let mut added = 0usize;
    for seq in variants {
        if contigs.len() >= cap {
            break;
        }
        let rev = rc(&seq);
        if seen.insert(seq.clone()) {
            seen.insert(rev);
            contigs.push((format!(">ivanka_native_novel_{added}"), seq));
            added += 1;
        }
    }
    if added != 0 {
        eprintln!("IVANKA_NOVEL_PATHS_ADDED {added}");
    }
}
