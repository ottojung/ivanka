//! Dense original-molecule ids from observed UMI tokens.

use super::HashMap;

/// Compress equal tokens to dense ids in first-appearance order: exact UMI
/// equality is original-molecule identity. The pair-identity experiment first
/// merges groups observed on one read pair, because a UMI error can split one
/// amplified molecule into several apparently independent groups.
pub(crate) fn finish(umis: Vec<String>, valid: bool, seqs: &[Vec<u8>]) -> Vec<u32> {
    if !valid {
        return Vec::new();
    }
    let mut ids = HashMap::<&str, u32>::new();
    let exact: Vec<u32> = umis
        .iter()
        .map(|umi| {
            let next = ids.len() as u32;
            *ids.entry(umi.as_str()).or_insert(next)
        })
        .collect();
    #[cfg(feature = "umi-pair-identity-experiment")]
    {
        return super::cluster::merge(&exact, seqs);
    }
    #[cfg(not(feature = "umi-pair-identity-experiment"))]
    {
        let _ = seqs;
        exact
    }
}
