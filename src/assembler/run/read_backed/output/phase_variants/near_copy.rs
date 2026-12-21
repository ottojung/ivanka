use super::gate;

/// Append the novel family under the near-copy rule.
pub(super) fn append(contigs: &mut Vec<(String, Vec<u8>)>, variants: Vec<Vec<u8>>, cap: usize) {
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
