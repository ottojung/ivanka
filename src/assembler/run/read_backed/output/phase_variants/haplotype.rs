use super::gate;

/// Append the novel family under one haplotype identity.
///
/// The gate counts connected clusters of full-length entries under the same
/// half-containment relation that decides suppression, so a fragment of one
/// haplotype cannot be counted as a second. Every path is judged once against
/// the selection as it was before any novel path was admitted, which keeps the
/// admitted set a superset of the ordinary one whenever the cap is not hit.
pub(super) fn append(contigs: &mut Vec<(String, Vec<u8>)>, variants: Vec<Vec<u8>>, cap: usize) {
    let complete = gate::several(contigs, &variants);
    for seq in variants {
        if contigs.len() >= cap {
            eprintln!("IVANKA_NOVEL_APPEND cap len={}", seq.len());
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
