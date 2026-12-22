//! Append the novel family under the near-copy rule.

#[cfg(feature = "component-near-copy-budget-experiment")]
use super::budget;
#[cfg(not(feature = "component-near-copy-budget-experiment"))]
use super::gate;

/// Append the novel family under the near-copy rule.
#[cfg(any(test, feature = "haplotype-cluster-experiment"))]
pub(super) fn append(contigs: &mut Vec<(String, Vec<u8>)>, variants: Vec<Vec<u8>>, cap: usize) {
    append_attested(
        contigs,
        variants.into_iter().map(|seq| (seq, false)).collect(),
        cap,
    );
}

/// Append the novel family, letting a component-attested entry bypass the
/// near-copy rule. The boolean is direct original-pair evidence, while the
/// k-mer test is only a proxy for "already represented".
#[cfg(feature = "component-near-copy-budget-experiment")]
pub(super) fn append_attested(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<(Vec<u8>, bool)>,
    cap: usize,
) {
    budget::append(contigs, variants, cap);
}

/// With the experiment off every boolean is false and this is exactly
/// `append`.
#[cfg(not(feature = "component-near-copy-budget-experiment"))]
pub(super) fn append_attested(
    contigs: &mut Vec<(String, Vec<u8>)>,
    variants: Vec<(Vec<u8>, bool)>,
    cap: usize,
) {
    let sequences: Vec<Vec<u8>> = variants.iter().map(|(seq, _)| seq.clone()).collect();
    let complete = gate::two_haplotypes(contigs, &sequences);
    for (seq, attested) in variants {
        if contigs.len() >= cap {
            break;
        }
        if complete && !attested && gate::near_copy(&seq, contigs) {
            eprintln!("IVANKA_NOVEL_APPEND near_copy len={}", seq.len());
            continue;
        }
        eprintln!(
            "IVANKA_NOVEL_APPEND len={}{}",
            seq.len(),
            if attested { " attested" } else { "" }
        );
        contigs.push((format!(">ivanka_novel len={}", seq.len()), seq));
    }
}
