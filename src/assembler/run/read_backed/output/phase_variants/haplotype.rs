use super::{gate, near_copy};

/// Append the novel family under one haplotype identity.
///
/// The cluster count decides whether the ordinary near-copy policy applies at
/// all. With at least two clusters the ordinary policy runs unchanged; with a
/// single cluster no novel path is suppressed, so the family is emitted up to
/// the cap. A fragment of one haplotype joins that haplotype's cluster, so it
/// can no longer prove a second one and veto paths the ordinary run admits.
///
/// H087 originally claimed that every decision was made against the selection
/// as it was before any admission. That was not what the code did: the
/// near-copy check saw variants admitted earlier in the same loop. The
/// corrected structure removes the question instead of restating the proof.
/// When several clusters exist the ordinary policy is delegated to, so its
/// order-dependent selection is exactly the ordinary one; when one cluster
/// exists nothing is suppressed. The admitted set is therefore a superset of
/// the ordinary one except when the cap truncates the family.
pub(super) fn append(contigs: &mut Vec<(String, Vec<u8>)>, variants: Vec<Vec<u8>>, cap: usize) {
    if gate::several(contigs, &variants) {
        near_copy::append(contigs, variants, cap);
        return;
    }
    for seq in variants {
        if contigs.len() >= cap {
            eprintln!("IVANKA_NOVEL_APPEND cap len={}", seq.len());
            break;
        }
        eprintln!("IVANKA_NOVEL_APPEND len={}", seq.len());
        contigs.push((format!(">ivanka_novel len={}", seq.len()), seq));
    }
}
