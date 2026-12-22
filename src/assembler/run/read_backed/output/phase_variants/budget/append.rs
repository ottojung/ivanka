//! Append the novel family under the per-case attribution budget.

use super::gate;
use super::select::select;

pub(crate) fn append(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<(Vec<u8>, bool)>,
    cap: usize,
) {
    let base = contigs.clone();
    let sequences: Vec<Vec<u8>> = variants.iter().map(|(seq, _)| seq.clone()).collect();
    let complete = gate::two_haplotypes(contigs, &sequences);
    let selected = select(&variants, &base, cap.saturating_sub(contigs.len()));
    let mut pending = selected.iter().filter(|&&chosen| chosen).count();
    for (index, (seq, attested)) in variants.into_iter().enumerate() {
        if contigs.len() >= cap {
            break;
        }
        if attested {
            if selected[index] {
                pending -= 1;
                eprintln!("IVANKA_NOVEL_APPEND len={} attested budgeted", seq.len());
                contigs.push((format!(">ivanka_novel len={}", seq.len()), seq));
            }
            continue;
        }
        if complete && gate::near_copy(&seq, contigs) {
            eprintln!("IVANKA_NOVEL_APPEND near_copy len={}", seq.len());
            continue;
        }
        if contigs.len() + 1 + pending > cap {
            eprintln!("IVANKA_NOVEL_APPEND reserved_reject len={}", seq.len());
            continue;
        }
        eprintln!("IVANKA_NOVEL_APPEND len={}", seq.len());
        contigs.push((format!(">ivanka_novel len={}", seq.len()), seq));
    }
}
